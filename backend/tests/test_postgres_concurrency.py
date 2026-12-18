"""Races on a real PostgreSQL server: payment activation, duplicate webhooks, duplicate book builds.

The rest of the suite uses SQLite, which has no row locks and serialises writers, so it cannot show
what happens when two requests arrive at the same moment. These tests run only when
CBM_TEST_POSTGRES_URL points at an empty, disposable, local PostgreSQL database (the same rules as
tests/test_migrations.py); they create the schema, use it from several threads at once, and drop it.

    CBM_TEST_POSTGRES_URL=postgresql+psycopg://user@localhost:5432/cbm_race_test python -m pytest tests/test_postgres_concurrency.py
"""

import hashlib
import hmac
import json
import os
import threading
from collections.abc import Callable, Iterator

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import subscriptions
from app.database import Base, get_db
from app.main import app
from app.models import (
    Conference,
    GenerationJob,
    Payment,
    PaymentEvent,
    RegistrationStatus,
    Subscription,
    SubscriptionPlan,
    University,
    UniversityRegistrationRequest,
    User,
)
from app.payments import RazorpayProvider
from app.payments.base import GatewayPayment

POSTGRES_TEST_URL = os.environ.get("CBM_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_TEST_URL, reason="set CBM_TEST_POSTGRES_URL to a disposable local PostgreSQL database")

ORDER_ID = "order_RACE00001"
PAYMENT_ID = "pay_RACE00001"
WEBHOOK_SECRET = "race-test-webhook-secret"
EMAIL = "dean@race.example.edu"
THREADS = 6


@pytest.fixture()
def sessions() -> Iterator[sessionmaker]:
    url = make_url(POSTGRES_TEST_URL)
    if url.get_backend_name() != "postgresql":
        pytest.fail("CBM_TEST_POSTGRES_URL must be a PostgreSQL URL")
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("Refusing to run against a non-local PostgreSQL server")
    if "test" not in (url.database or "").lower():
        pytest.fail("Refusing to run: the database name must contain 'test' to show it is disposable")
    engine = create_engine(POSTGRES_TEST_URL, pool_size=THREADS + 2)
    try:
        if set(inspect(engine).get_table_names()) - {"alembic_version"}:
            pytest.fail("Refusing to run: the test database is not empty")
        Base.metadata.create_all(engine)
        yield sessionmaker(bind=engine, autoflush=False)
    finally:
        Base.metadata.drop_all(engine)
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        engine.dispose()


def _seed_payment(factory: sessionmaker) -> str:
    with factory() as db:
        plan = SubscriptionPlan(code="institution", name="Institution", price_minor=7499900, currency="INR", duration_months=12, is_placeholder=False)
        db.add(plan)
        db.flush()
        registration = UniversityRegistrationRequest(
            university_name="Race University",
            requested_slug="race-university",
            contact_name="Dr. Race",
            contact_email=EMAIL,
            flow="subscription",
            plan_id=plan.id,
            access_key_hash=hashlib.sha256(b"race-access-key").hexdigest(),
            status=RegistrationStatus.AWAITING_PAYMENT.value,
        )
        db.add(registration)
        db.flush()
        payment = Payment(
            registration_id=registration.id,
            plan_id=plan.id,
            provider="razorpay",
            environment="production",
            provider_order_id=ORDER_ID,
            amount_minor=7499900,
            currency="INR",
        )
        db.add(payment)
        db.commit()
        return payment.id


def _all_at_once(count: int, work: Callable[[int], object]) -> list[object]:
    """Start `count` threads behind a barrier so they hit the database together."""
    barrier = threading.Barrier(count)
    results: list[object] = [None] * count

    def run(index: int) -> None:
        barrier.wait()
        try:
            results[index] = work(index)
        except Exception as exc:  # recorded, so the assertions show what went wrong
            results[index] = f"error: {type(exc).__name__}: {exc}"

    threads = [threading.Thread(target=run, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results


def _activation_counts(factory: sessionmaker) -> tuple[int, int, int, str]:
    with factory() as db:
        return (
            db.scalar(select(func.count()).select_from(University)),
            db.scalar(select(func.count()).select_from(Subscription)),
            db.scalar(select(func.count()).select_from(User).where(User.email == EMAIL)),
            db.scalar(select(Payment.status).where(Payment.provider_order_id == ORDER_ID)),
        )


def test_simultaneous_confirmations_activate_the_organization_exactly_once(sessions, monkeypatch) -> None:
    # The browser's /payments/verify and several webhook deliveries can all confirm the same payment
    # at the same moment. settle() locks the payment row, so only one of them activates.
    monkeypatch.setattr(subscriptions, "send_email", lambda *args, **kwargs: True)
    payment_id = _seed_payment(sessions)
    captured = GatewayPayment(payment_id=PAYMENT_ID, order_id=ORDER_ID, amount_minor=7499900, currency="INR", status="captured")

    def confirm(index: int) -> str:
        with sessions() as db:
            payment = db.get(Payment, payment_id)
            outcome = subscriptions.settle(db, payment, captured, via="checkout" if index == 0 else "webhook", background=BackgroundTasks())
            db.commit()
            return outcome

    outcomes = _all_at_once(THREADS, confirm)
    assert sorted(outcomes) == ["activated"] + ["already_paid"] * (THREADS - 1), outcomes
    assert _activation_counts(sessions) == (1, 1, 1, "paid")


def test_the_same_webhook_delivered_concurrently_is_processed_once(sessions, monkeypatch) -> None:
    # Razorpay retries deliveries; parallel copies of one event must not activate twice.
    monkeypatch.setattr(subscriptions, "send_email", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        subscriptions,
        "get_provider",
        lambda: RazorpayProvider(key_id="rzp_test_race", key_secret="race-key-secret", webhook_secret=WEBHOOK_SECRET, api_base="https://api.razorpay.test"),
    )

    def db_override() -> Iterator[Session]:
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = db_override
    try:
        _seed_payment(sessions)
        entity = {"id": PAYMENT_ID, "entity": "payment", "order_id": ORDER_ID, "amount": 7499900, "currency": "INR", "status": "captured"}
        body = json.dumps({"entity": "event", "event": "payment.captured", "payload": {"payment": {"entity": entity}}}).encode()
        headers = {
            "Content-Type": "application/json",
            "X-Razorpay-Signature": hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest(),
            "X-Razorpay-Event-Id": "evt_RACE_1",
        }

        def deliver(_: int) -> dict:
            # No "with": the application's lifespan (background PDF worker) is not needed here.
            client = TestClient(app)
            response = client.post("/subscriptions/payments/razorpay/webhook", content=body, headers=headers)
            assert response.status_code == 200, response.text
            return response.json()

        answers = _all_at_once(THREADS, deliver)
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert answers.count({"status": "ok", "outcome": "activated"}) == 1, answers
    assert answers.count({"status": "duplicate"}) == THREADS - 1, answers
    assert _activation_counts(sessions) == (1, 1, 1, "paid")
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(PaymentEvent)) == 1


def test_parallel_book_builds_for_the_same_book_start_only_one_job(sessions) -> None:
    # Double clicks and parallel tabs: the partial unique index allows one queued/running job per book.
    with sessions() as db:
        university = University(name="Race University", slug="race-university")
        db.add(university)
        db.flush()
        conference = Conference(university_id=university.id, title="Race Conference", year=2026)
        db.add(conference)
        db.commit()
        university_id, conference_id = university.id, conference.id

    def start(_: int) -> str:
        with sessions() as db:
            db.add(GenerationJob(university_id=university_id, conference_id=conference_id, book_type="research-paper", options_json={}))
            try:
                db.commit()
                return "started"
            except IntegrityError:
                db.rollback()
                return "refused"

    outcomes = _all_at_once(THREADS, start)
    assert sorted(outcomes) == ["refused"] * (THREADS - 1) + ["started"], outcomes
    with sessions() as db:
        active = db.scalar(select(func.count()).select_from(GenerationJob).where(GenerationJob.status.in_(["queued", "running"])))
        assert active == 1
        # Once that build finishes, the next one may start.
        db.execute(GenerationJob.__table__.update().values(status="succeeded"))
        db.add(GenerationJob(university_id=university_id, conference_id=conference_id, book_type="research-paper", options_json={}))
        db.commit()

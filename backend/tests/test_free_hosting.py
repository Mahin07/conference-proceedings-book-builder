"""Settings and request handling for the free-hosting demo (Vercel in front, Render, Neon).

Everything here is off by default; these tests also show that the defaults keep the existing
production behaviour.
"""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import rate_limit
from app.config import Settings, get_settings
from app.database import engine_options
from app.origin_guard import OriginSecretMiddleware

SECRET = "s" * 40
BASE = {"jwt_secret": "x" * 40, "app_environment": "production"}


# ---------------------------------------------------------------- database URL and pool


@pytest.mark.parametrize(
    "given, expected",
    [
        ("postgresql://u:p@ep-x.neon.tech/db?sslmode=require", "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require"),
        ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("sqlite+pysqlite:///:memory:", "sqlite+pysqlite:///:memory:"),
    ],
)
def test_dashboard_style_database_urls_use_the_installed_driver(given, expected):
    assert Settings(**BASE, database_url=given).database_url == expected


def test_pool_settings_apply_to_postgresql_only():
    pg = Settings(**BASE, database_url="postgresql://u:p@h/db", database_pool_size=3, database_max_overflow=2, database_pool_recycle_seconds=240)
    assert engine_options(pg) == {"pool_pre_ping": True, "pool_size": 3, "max_overflow": 2, "pool_recycle": 240}
    assert engine_options(Settings(**BASE, database_url="sqlite+pysqlite:///:memory:")) == {"pool_pre_ping": True}


def test_pool_defaults_are_unchanged():
    options = engine_options(Settings(**BASE, database_url="postgresql://u:p@h/db"))
    assert options == {"pool_pre_ping": True, "pool_size": 5, "max_overflow": 10, "pool_recycle": -1}


def test_alembic_escapes_percent_signs_in_the_url():
    # A URL-encoded password ("p%40ss") would otherwise break Alembic's INI-style config.
    from configparser import ConfigParser

    url = Settings(**BASE, database_url="postgresql://u:p%40ss@h/db").database_url
    parser = ConfigParser()
    parser.add_section("alembic")
    parser.set("alembic", "sqlalchemy.url", url.replace("%", "%%"))
    assert parser.get("alembic", "sqlalchemy.url") == "postgresql+psycopg://u:p%40ss@h/db"


# ---------------------------------------------------------------- proxy and demo settings


def test_short_proxy_secret_is_refused():
    with pytest.raises(ValidationError, match="PROXY_SHARED_SECRET"):
        Settings(**BASE, proxy_shared_secret="short")


def test_leftmost_mode_requires_the_proxy_secret_and_trusted_headers():
    with pytest.raises(ValidationError, match="leftmost"):
        Settings(**BASE, forwarded_for_mode="leftmost", trust_proxy_headers=True)
    with pytest.raises(ValidationError, match="leftmost"):
        Settings(**BASE, forwarded_for_mode="leftmost", proxy_shared_secret=SECRET)
    ok = Settings(**BASE, forwarded_for_mode="leftmost", trust_proxy_headers=True, proxy_shared_secret=SECRET)
    assert ok.forwarded_for_mode == "leftmost"


def test_demo_mode_refuses_live_payment_keys_and_short_passwords():
    with pytest.raises(ValidationError, match="live Razorpay"):
        Settings(**BASE, demo_mode=True, razorpay_key_id="rzp_live_abc")
    with pytest.raises(ValidationError, match="DEMO_PASSWORD"):
        Settings(**BASE, demo_mode=True, demo_password="short")
    assert Settings(**BASE, demo_mode=True, razorpay_key_id="rzp_test_abc").razorpay_key_id == "rzp_test_abc"
    # Outside demo mode, live keys stay allowed as before.
    assert Settings(**BASE, razorpay_key_id="rzp_live_abc").razorpay_key_id == "rzp_live_abc"


# ---------------------------------------------------------------- client address


def _request(forwarded):
    return SimpleNamespace(headers={"x-forwarded-for": forwarded}, client=SimpleNamespace(host="10.0.0.9"))


def test_leftmost_mode_reads_the_address_the_front_proxy_wrote(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "trust_proxy_headers", True)
    monkeypatch.setattr(settings, "forwarded_for_mode", "leftmost")
    # Vercel replaced the header with the visitor's address; Render's proxies appended theirs.
    assert rate_limit.client_ip(_request("203.0.113.7, 76.76.21.1, 10.10.0.4")) == "203.0.113.7"


def test_default_mode_is_unchanged(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "trust_proxy_headers", True)
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    assert settings.forwarded_for_mode == "rightmost"
    assert rate_limit.client_ip(_request("6.6.6.6, 203.0.113.7")) == "203.0.113.7"


# ---------------------------------------------------------------- origin secret


@pytest.fixture
def guarded() -> TestClient:
    inner = FastAPI()

    @inner.get("/health")
    def health():
        return {"status": "ok"}

    @inner.post("/health")
    def health_post():
        return {"status": "posted"}

    @inner.get("/conferences")
    def conferences():
        return []

    inner.add_middleware(OriginSecretMiddleware, secret=SECRET)
    return TestClient(inner)


def test_health_check_stays_open_for_the_host(guarded):
    assert guarded.get("/health").status_code == 200
    assert guarded.head("/health").status_code in (200, 405)  # never 403


def test_requests_that_bypass_the_proxy_are_refused(guarded):
    for headers in ({}, {"X-Origin-Secret": "wrong"}, {"X-Origin-Secret": SECRET[:-1]}):
        response = guarded.get("/conferences", headers=headers)
        assert response.status_code == 403
        assert response.headers["cache-control"] == "no-store"
        assert "through the site" in response.json()["detail"]
    assert guarded.post("/health").status_code == 403  # only GET/HEAD /health is open


def test_requests_through_the_proxy_pass(guarded):
    assert guarded.get("/conferences", headers={"X-Origin-Secret": SECRET}).status_code == 200


def test_guard_is_off_without_a_secret():
    inner = FastAPI()

    @inner.get("/conferences")
    def conferences():
        return []

    inner.add_middleware(OriginSecretMiddleware, secret="")
    assert TestClient(inner).get("/conferences").status_code == 200


# ---------------------------------------------------------------- book size guard (GENERATE_MAX_INPUT_MB)


def test_books_too_large_for_the_servers_memory_are_refused_before_rendering(tmp_path):
    from app.book_generation import GenerationFailed, _check_input_size

    big = tmp_path / "poster.jpg"
    big.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
    small = tmp_path / "logo.png"
    small.write_bytes(b"x" * 1000)
    paths = [big, small, None, tmp_path / "erased.pdf"]  # missing files and empty slots are ignored

    with pytest.raises(GenerationFailed) as refused:
        _check_input_size(Settings(**BASE, generate_max_input_mb=2), paths)
    assert refused.value.status_code == 413
    assert "up to 2 MB" in refused.value.message
    _check_input_size(Settings(**BASE, generate_max_input_mb=3), paths)  # fits
    _check_input_size(Settings(**BASE), paths)  # default: no limit, as before

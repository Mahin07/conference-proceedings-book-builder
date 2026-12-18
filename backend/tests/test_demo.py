"""Portfolio demo (DEMO_MODE): fictional dataset, shared accounts, files erased by free hosting."""

import hashlib
import shutil
from pathlib import Path

import pytest
from sqlalchemy import select

from app import demo
from app.config import get_settings
from app.models import Conference, Document, Membership, University, User

PASSWORD = "Demo-password-for-tests-123"


@pytest.fixture
def demo_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(settings, "demo_password", PASSWORD)
    return settings


def _owner_headers(client):
    login = client.post("/auth/login", json={"email": demo.ACCOUNTS["owner"], "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _conference(db, key):
    title = demo.RESEARCH_CONFERENCE[0] if key == "research" else demo.POSTER_CONFERENCE[0]
    return db.scalar(select(Conference).where(Conference.title == title))


def test_ensure_creates_a_fictional_dataset_through_the_api(client, db, demo_settings):
    report = demo.ensure(db, client, demo_settings)
    assert "university Demo Institute of Technology" in report.created
    university = db.scalar(select(University).where(University.slug == demo.UNIVERSITY_SLUG))
    members = {m.role for m in db.scalars(select(Membership).where(Membership.university_id == university.id))}
    assert members == {"owner", "editor", "viewer"}
    # Only reserved example.com addresses: no real person's data.
    assert all(email.endswith("@example.com") for email in demo.ACCOUNTS.values())

    headers = _owner_headers(client)
    research = _conference(db, "research")
    papers = client.get(f"/conferences/{research.id}/papers", headers=headers).json()
    assert len(papers) == len(demo.PAPERS)
    assert all(p["processing_status"] == "finalized" for p in papers), [p["processing_status"] for p in papers]
    posters = client.get(f"/conferences/{_conference(db, 'poster').id}/posters", headers=headers).json()
    assert len(posters) == len(demo.POSTERS)
    front = client.get(f"/conferences/{research.id}/front-matter?book_type=research-paper", headers=headers).json()
    assert "fictional" in front["fm"]["preface"]["text"]

    # A second run changes nothing.
    assert demo.ensure(db, client, demo_settings).lines() == ["demo data already complete"]


def test_demo_files_are_restored_after_the_host_erases_the_disk(client, db, demo_settings):
    demo.ensure(db, client, demo_settings)
    storage = Path(demo_settings.paper_storage_dir)
    seeded = list(db.scalars(select(Document).where(Document.kind.in_(["research_paper", "poster"]))))
    assert seeded
    shutil.rmtree(storage)  # what Render Free does on every sleep, restart and redeploy

    report = demo.ensure(db, client, demo_settings)
    assert len(report.restored_files) >= len(demo.PAPERS) + len(demo.POSTERS) + 2  # + cover and logo
    assert report.created == []  # nothing duplicated
    files = demo.demo_files()
    for document in seeded:
        restored = next(storage.rglob(Path(document.storage_key).name))
        assert hashlib.sha256(restored.read_bytes()).hexdigest() == document.sha256 == hashlib.sha256(files[document.original_filename]).hexdigest()

    # Book generation works again straight away.
    built = client.post(f"/conferences/{_conference(db, 'research').id}/books/research-paper/generate", headers=_owner_headers(client), json={})
    assert built.status_code == 201, built.text
    assert built.json()["page_count"] > 3


def test_ensure_repairs_what_visitors_changed(client, db, demo_settings):
    demo.ensure(db, client, demo_settings)
    editor = db.scalar(select(User).where(User.email == demo.ACCOUNTS["editor"]))
    viewer = db.scalar(select(User).where(User.email == demo.ACCOUNTS["viewer"]))
    editor.is_active = False
    db.scalar(select(Membership).where(Membership.user_id == viewer.id)).role = "owner"
    research = _conference(db, "research")
    paper = db.scalar(select(Document).where(Document.conference_id == research.id, Document.kind == "research_paper"))
    db.delete(paper)
    db.commit()

    report = demo.ensure(db, client, demo_settings)
    db.expire_all()
    assert editor.is_active is True
    assert db.scalar(select(Membership).where(Membership.user_id == viewer.id)).role == "viewer"
    assert any(line.startswith("paper ") for line in report.created)
    assert len(list(db.scalars(select(Document).where(Document.conference_id == research.id, Document.kind == "research_paper")))) == len(demo.PAPERS)


def test_new_demo_password_from_the_dashboard_is_applied(client, db, demo_settings, monkeypatch):
    demo.ensure(db, client, demo_settings)
    monkeypatch.setattr(demo_settings, "demo_password", "Another-demo-password-456")
    report = demo.ensure(db, client, demo_settings)
    assert any("password of" in line for line in report.repaired)
    assert client.post("/auth/login", json={"email": demo.ACCOUNTS["viewer"], "password": "Another-demo-password-456"}).status_code == 200


def test_shared_demo_accounts_cannot_change_their_password(client, db, demo_settings):
    demo.ensure(db, client, demo_settings)
    response = client.post(
        "/auth/change-password",
        headers=_owner_headers(client),
        json={"current_password": PASSWORD, "new_password": "Visitor-chose-this-999"},
    )
    assert response.status_code == 403
    assert "demo account" in response.json()["detail"]
    assert client.post("/auth/login", json={"email": demo.ACCOUNTS["owner"], "password": PASSWORD}).status_code == 200


def test_demo_accounts_are_ordinary_outside_demo_mode(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "demo_mode", False)
    assert demo.is_demo_account(demo.ACCOUNTS["owner"], settings) is False


def test_ensure_refuses_to_run_outside_demo_mode_or_without_a_password(client, db, monkeypatch):
    settings = get_settings()
    with pytest.raises(demo.DemoSetupError, match="DEMO_MODE"):
        demo.ensure(db, client, settings)
    monkeypatch.setattr(settings, "demo_mode", True)
    with pytest.raises(demo.DemoSetupError, match="DEMO_PASSWORD"):
        demo.ensure(db, client, settings)
    assert db.scalar(select(University).where(University.slug == demo.UNIVERSITY_SLUG)) is None


def _visitor_upload_then_erase(client, db, headers):
    research = _conference(db, "research")
    files = {"file": ("visitor.pdf", demo.paper_pdf(demo.DemoPaper("visitor.pdf", "Visitor paper", ("V",), "a", ("k",), ())), "application/pdf")}
    uploaded = client.post(f"/conferences/{research.id}/papers", headers=headers, files=files)
    assert uploaded.status_code == 201, uploaded.text
    document = db.get(Document, uploaded.json()["id"])
    path = Path(get_settings().paper_storage_dir) / document.storage_key
    path.unlink()  # the free host restarted; demo files come back, visitor files cannot
    return research


def test_demo_generation_leaves_out_erased_visitor_files_with_a_warning(client, db, demo_settings):
    demo.ensure(db, client, demo_settings)
    headers = _owner_headers(client)
    research = _visitor_upload_then_erase(client, db, headers)
    built = client.post(f"/conferences/{research.id}/books/research-paper/generate", headers=headers, json={})
    assert built.status_code == 201, built.text
    assert any("Left out 1 paper" in w and "visitor" in w for w in built.json()["warnings"]), built.json()["warnings"]


def test_outside_demo_mode_missing_files_still_stop_the_book(client, db, demo_settings, monkeypatch):
    demo.ensure(db, client, demo_settings)
    headers = _owner_headers(client)
    research = _visitor_upload_then_erase(client, db, headers)
    monkeypatch.setattr(demo_settings, "demo_mode", False)
    built = client.post(f"/conferences/{research.id}/books/research-paper/generate", headers=headers, json={})
    assert built.status_code == 409
    assert "missing from storage" in built.json()["detail"] and "demo server" not in built.json()["detail"]


def test_an_erased_generated_pdf_explains_itself_in_demo_mode(client, db, demo_settings):
    demo.ensure(db, client, demo_settings)
    headers = _owner_headers(client)
    research = _conference(db, "research")
    built = client.post(f"/conferences/{research.id}/books/research-paper/generate", headers=headers, json={}).json()
    for pdf in Path(demo_settings.paper_storage_dir).rglob("generated/**/*.pdf"):
        pdf.unlink()
    response = client.get(f"/conferences/{research.id}/downloads/{built['id']}", headers=headers)
    assert response.status_code == 404
    assert "generate the book again" in response.json()["detail"]

"""Cross-university isolation.

Every protected read is scoped to the caller's own university. Guessing or supplying
another tenant's identifier must never return that tenant's data.
"""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Conference, Role
from factories import (
    add_member,
    auth_headers,
    create_conference,
    email_for,
    login,
    register_university,
    university_id_for,
)


def _seed_two_universities(client: TestClient, db: Session) -> dict[str, object]:
    alpha_token = register_university(client, "alpha")
    beta_token = register_university(client, "beta")
    alpha_id = university_id_for(client, alpha_token)
    beta_id = university_id_for(client, beta_token)

    alpha_conference = create_conference(
        db, university_id=alpha_id, external_id="alpha-1", title="Alpha Conference"
    )
    beta_conference = create_conference(
        db, university_id=beta_id, external_id="beta-1", title="Beta Conference"
    )
    return {
        "alpha_token": alpha_token,
        "beta_token": beta_token,
        "alpha_id": alpha_id,
        "beta_id": beta_id,
        "alpha_conference_id": alpha_conference.id,
        "beta_conference_id": beta_conference.id,
    }


def test_conference_list_only_contains_the_callers_university(
    client: TestClient, db: Session
) -> None:
    seeded = _seed_two_universities(client, db)

    alpha_list = client.get("/conferences", headers=auth_headers(seeded["alpha_token"])).json()
    beta_list = client.get("/conferences", headers=auth_headers(seeded["beta_token"])).json()

    assert [row["id"] for row in alpha_list] == [seeded["alpha_conference_id"]]
    assert [row["id"] for row in beta_list] == [seeded["beta_conference_id"]]


def test_conference_list_supports_platform_managed_conferences(
    client: TestClient, db: Session
) -> None:
    seeded = _seed_two_universities(client, db)
    manual_conference = Conference(
        university_id=seeded["alpha_id"],
        title="Platform-managed Conference",
        year=2026,
    )
    db.add(manual_conference)
    db.commit()

    response = client.get(
        "/conferences",
        headers=auth_headers(seeded["alpha_token"]),
    )

    assert response.status_code == 200
    row = next(item for item in response.json() if item["id"] == manual_conference.id)
    assert row["source_system"] is None
    assert row["source_external_id"] is None


def test_direct_id_lookup_across_universities_is_hidden(client: TestClient, db: Session) -> None:
    seeded = _seed_two_universities(client, db)

    own = client.get(
        f"/conferences/{seeded['alpha_conference_id']}",
        headers=auth_headers(seeded["alpha_token"]),
    )
    foreign = client.get(
        f"/conferences/{seeded['alpha_conference_id']}",
        headers=auth_headers(seeded["beta_token"]),
    )

    assert own.status_code == 200
    # 404 rather than 403: the API must not confirm that the identifier exists.
    assert foreign.status_code == 404


def test_a_client_cannot_supply_its_own_tenant_filter(client: TestClient, db: Session) -> None:
    seeded = _seed_two_universities(client, db)

    response = client.get(
        "/conferences",
        headers=auth_headers(seeded["beta_token"]),
        params={"university_id": seeded["alpha_id"]},
    )

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [seeded["beta_conference_id"]]


def test_unknown_conference_id_is_not_found(client: TestClient, db: Session) -> None:
    seeded = _seed_two_universities(client, db)

    response = client.get(
        "/conferences/00000000-0000-0000-0000-000000000000",
        headers=auth_headers(seeded["alpha_token"]),
    )

    assert response.status_code == 404


def test_audit_events_do_not_leak_across_universities(client: TestClient, db: Session) -> None:
    seeded = _seed_two_universities(client, db)

    alpha_events = client.get("/audit-events", headers=auth_headers(seeded["alpha_token"])).json()
    beta_events = client.get("/audit-events", headers=auth_headers(seeded["beta_token"])).json()

    assert alpha_events and beta_events

    # Every audit row the caller receives must belong to the caller's own university.
    assert {event["university_id"] for event in alpha_events} == {seeded["alpha_id"]}
    assert {event["university_id"] for event in beta_events} == {seeded["beta_id"]}
    assert {event["id"] for event in alpha_events}.isdisjoint(
        {event["id"] for event in beta_events}
    )


def test_an_editor_of_another_university_cannot_read_a_conference(
    client: TestClient, db: Session
) -> None:
    seeded = _seed_two_universities(client, db)
    add_member(
        db,
        university_id=seeded["beta_id"],
        slug="beta",
        role=Role.EDITOR,
        local="editor",
    )
    editor_token = login(client, email_for("beta", "editor"))

    response = client.get(
        f"/conferences/{seeded['alpha_conference_id']}",
        headers=auth_headers(editor_token),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conference not found"

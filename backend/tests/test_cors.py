from fastapi.testclient import TestClient
import pytest

from app.config import Settings


def test_cors_preflight_allows_localhost_frontend_aliases(client: TestClient) -> None:
    for origin in ("http://localhost:3001", "http://127.0.0.1:3001"):
        response = client.options(
            "/conferences/00000000-0000-0000-0000-000000000000/papers",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_cors_exposes_pdf_range_headers(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:3001"})

    exposed_headers = response.headers["access-control-expose-headers"]
    assert response.status_code == 200
    assert "Accept-Ranges" in exposed_headers
    assert "Content-Range" in exposed_headers


def test_production_settings_rejects_development_jwt_secret() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_environment="production", jwt_secret="development-only-secret-change-before-use-123456")


def test_production_settings_rejects_short_jwt_secret() -> None:
    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings(app_environment="production", jwt_secret="too-short")


def test_api_responses_carry_security_headers(client) -> None:
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_cors_preflight_still_works_with_security_headers(client) -> None:
    response = client.options(
        "/conferences",
        headers={"Origin": "http://localhost:3001", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3001"

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import ADMIN_PASSWORD, ADMIN_USERNAME


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_login_session_and_logout(client: TestClient):
    assert client.get("/api/v1/auth/me").status_code == 401

    bad = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": "wrong"},
    )
    assert bad.status_code == 401

    ok = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert ok.status_code == 200
    assert ok.json()["username"] == ADMIN_USERNAME
    assert ok.json()["role"] == "admin"

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["source"] == "session"
    assert me.json()["scopes"] == ["read", "write"]

    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_api_token_lifecycle_and_scopes(app, session_client):
    created = session_client.post(
        "/api/v1/tokens",
        json={"name": "jenkins", "scopes": ["read", "write"]},
    )
    assert created.status_code == 201
    payload = created.json()
    token = payload["token"]
    assert token.startswith("tdf_")
    assert payload["token_prefix"] == token[:12]

    fresh = TestClient(app)
    headers = {"Authorization": f"Bearer {token}"}
    me = fresh.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["source"] == "token"
    assert me.json()["user"]["username"] == ADMIN_USERNAME

    readonly = session_client.post(
        "/api/v1/tokens", json={"name": "reader", "scopes": ["read"]}
    ).json()["token"]
    read_headers = {"Authorization": f"Bearer {readonly}"}
    assert fresh.get("/api/v1/projects", headers=read_headers).status_code == 200
    denied = fresh.post(
        "/api/v1/projects", json={"name": "blocked"}, headers=read_headers
    )
    assert denied.status_code == 403

    listed = session_client.get("/api/v1/tokens").json()
    assert {row["id"] for row in listed} >= {payload["id"]}

    revoked = session_client.delete(f"/api/v1/tokens/{payload['id']}")
    assert revoked.status_code == 200
    assert fresh.get("/api/v1/auth/me", headers=headers).status_code == 401

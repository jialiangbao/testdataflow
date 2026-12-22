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


def test_saved_token_can_be_copied_only_with_authorized_session(app, session_client):
    from testdataflow.models import ApiToken, User
    from testdataflow.security import hash_password

    created = session_client.post("/api/v1/tokens", json={"name": "saved-key"}).json()
    secret_url = f"/api/v1/tokens/{created['id']}/secret"
    for _ in range(2):
        response = session_client.get(secret_url)
        assert response.status_code == 200
        assert response.json()["token"] == created["token"]
        assert response.headers["Cache-Control"] == "no-store"
    with app.state.db.SessionLocal() as db:
        row = db.get(ApiToken, created["id"])
        assert row.secret_encrypted
        assert created["token"] not in row.secret_encrypted
        db.add(User(username="other", password_hash=hash_password("otherpw"), role="member"))
        db.commit()
    assert created["token"] not in session_client.get("/tokens").text
    assert "secret_encrypted" not in session_client.get("/api/v1/tokens").text
    assert TestClient(app).get(secret_url).status_code == 401
    assert session_client.get(secret_url, headers={"Authorization": f"Bearer {created['token']}"}).status_code == 403
    other = TestClient(app)
    other.post("/api/v1/auth/login", json={"username": "other", "password": "otherpw"})
    assert other.get(secret_url).status_code == 403
    session_client.delete(f"/api/v1/tokens/{created['id']}")
    assert session_client.get(secret_url).status_code == 404


def test_legacy_token_migration_keeps_authentication(app, session_client):
    created = session_client.post("/api/v1/tokens", json={"name": "legacy"}).json()
    with app.state.db.engine.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE api_tokens DROP COLUMN secret_encrypted")
    app.state.db.create_all()
    app.state.db.create_all()
    assert session_client.get(f"/api/v1/tokens/{created['id']}/secret").status_code == 409
    assert session_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {created['token']}"}).status_code == 200

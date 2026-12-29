from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from testdataflow import __version__

from .conftest import ADMIN_PASSWORD, ADMIN_USERNAME


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "testdataflow", "version": __version__}
    assert client.app.openapi()["info"]["version"] == __version__
    login_page = client.get("/login").text
    assert f"TestDataFlow v{__version__}" in login_page
    assert "/static/testdataflow-icon.png" in login_page
    assert 'class="brand-logo"' in login_page


def test_workspace_displays_product_version(session_client):
    response = session_client.get("/")
    assert f'<span class="product-version">v{__version__}</span>' in response.text
    assert "testdataflow-icon.png" in response.text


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


def test_profile_page_requires_login_and_shows_account(session_client, app):
    assert TestClient(app).get('/profile', follow_redirects=False).status_code == 303
    page = session_client.get('/profile')
    assert page.status_code == 200
    assert page.headers['cache-control'] == 'no-store'
    assert 'id="profile-form"' in page.text and 'id="password-form"' in page.text
    assert ADMIN_USERNAME in page.text and f'v{__version__}' in page.text
    session_client.cookies.set('tdf_language', 'en')
    english = session_client.get('/profile').text
    assert 'My profile' in english and 'Current password' in english and 'Product version' in english


def test_update_own_profile_and_escape_display_name(session_client):
    name = '<script>alert(1)</script>'
    saved = session_client.patch('/api/v1/auth/me', json={'display_name': '  ' + name + ' ', 'email': ' person@example.com '})
    assert saved.status_code == 200
    assert saved.json()['display_name'] == name and saved.json()['email'] == 'person@example.com'
    assert 'password_hash' not in saved.text and 'session_version' not in saved.text
    page = session_client.get('/profile').text
    assert name not in page and '&lt;script&gt;' in page
    assert session_client.get('/api/v1/auth/me').json()['user']['display_name'] == name
    cleared = session_client.patch('/api/v1/auth/me', json={'display_name': '', 'email': ''})
    assert cleared.status_code == 200
    assert cleared.json()['display_name'] is None and cleared.json()['email'] is None


@pytest.mark.parametrize('fields', [
    {'email': 'invalid-email'}, {'role': 'admin'}, {'username': 'changed'}, {'display_name': 'x' * 129},
])
def test_reject_invalid_or_privileged_profile_fields(session_client, fields):
    response = session_client.patch('/api/v1/auth/me', json={'display_name': '', 'email': '', **fields})
    assert response.status_code == 422
    assert session_client.get('/api/v1/auth/me').json()['user']['username'] == ADMIN_USERNAME


@pytest.mark.parametrize('current,new,confirm,status', [
    ('incorrect-current', 'changed-password-123', 'changed-password-123', 400),
    (ADMIN_PASSWORD, 'changed-password-123', 'different-password-456', 400),
    (ADMIN_PASSWORD, 'short', 'short', 422),
    (ADMIN_PASSWORD, '', '', 422),
])
def test_reject_invalid_password_change(session_client, current, new, confirm, status):
    response = session_client.post('/api/v1/auth/password', json={'current_password': current, 'new_password': new, 'confirm_password': confirm})
    assert response.status_code == status
    assert session_client.get('/api/v1/auth/me').status_code == 200
    if status == 422:
        assert '"input"' not in response.text


def test_reject_reusing_current_password(app, session_client):
    current = 'existing-long-password'
    from testdataflow.models import User
    from testdataflow.security import hash_password

    with app.state.db.SessionLocal() as db:
        user = db.get(User, session_client.get('/api/v1/auth/me').json()['user']['id'])
        user.password_hash = hash_password(current)
        db.commit()
    response = session_client.post('/api/v1/auth/password', json={'current_password': current, 'new_password': current, 'confirm_password': current})
    assert response.status_code == 400


def test_password_change_invalidates_all_sessions_but_keeps_keys(app, session_client):
    from testdataflow.models import User
    from testdataflow.security import hash_password, verify_password

    token = session_client.post('/api/v1/tokens', json={'name': 'password-change-key'}).json()['token']
    other_session = TestClient(app)
    other_session.post('/api/v1/auth/login', json={'username': ADMIN_USERNAME, 'password': ADMIN_PASSWORD})
    with app.state.db.SessionLocal() as db:
        db.add(User(username='unrelated-user', password_hash=hash_password('unrelated-password'), role='member'))
        db.commit()
    unrelated = TestClient(app)
    unrelated.post('/api/v1/auth/login', json={'username': 'unrelated-user', 'password': 'unrelated-password'})
    new = 'new-private-password-123'
    response = session_client.post('/api/v1/auth/password', json={'current_password': ADMIN_PASSWORD, 'new_password': new, 'confirm_password': new})
    assert response.status_code == 200
    assert session_client.get('/api/v1/auth/me').status_code == 401
    assert other_session.get('/api/v1/auth/me').status_code == 401
    assert unrelated.get('/api/v1/auth/me').status_code == 200
    assert TestClient(app).get('/api/v1/projects', headers={'Authorization': f'Bearer {token}'}).status_code == 200
    assert session_client.post('/api/v1/auth/login', json={'username': ADMIN_USERNAME, 'password': ADMIN_PASSWORD}).status_code == 401
    assert session_client.post('/api/v1/auth/login', json={'username': ADMIN_USERNAME, 'password': new}).status_code == 200
    with app.state.db.SessionLocal() as db:
        user = db.get(User, session_client.get('/api/v1/auth/me').json()['user']['id'])
        assert user.session_version == 1 and verify_password(new, user.password_hash)
        assert new not in user.password_hash


@pytest.mark.parametrize('method,path,payload', [
    ('PATCH', '/api/v1/auth/me', {'display_name': 'Blocked', 'email': ''}),
    ('POST', '/api/v1/auth/password', {'current_password': ADMIN_PASSWORD, 'new_password': 'new-password-123', 'confirm_password': 'new-password-123'}),
])
def test_profile_changes_require_a_session(app, session_client, method, path, payload):
    token = session_client.post('/api/v1/tokens', json={'name': 'not-profile-access'}).json()['token']
    fresh = TestClient(app)
    assert fresh.request(method, path, json=payload).status_code == 401
    denied = fresh.request(method, path, json=payload, headers={'Authorization': f'Bearer {token}'})
    assert denied.status_code == 403


def test_user_session_version_migration_is_idempotent(app, session_client):
    with app.state.db.engine.begin() as conn:
        conn.exec_driver_sql('ALTER TABLE users DROP COLUMN session_version')
    app.state.db.create_all()
    app.state.db.create_all()
    assert session_client.get('/api/v1/auth/me').status_code == 200

"""Mobile sign-in with a bearer token (ADR 0015): same sessions as the web cookie."""

import uuid

from sqlalchemy import func, select

from app.models.user import UserSession

ACCOUNT = {"email": "lina@example.com", "password": "correct horse battery"}


def signup(client):
    r = client.post("/api/v1/auth/token/register", json={**ACCOUNT, "language": "ar"})
    assert r.status_code == 201, r.text
    return r.json()


def test_register_and_login_return_a_token_and_no_cookie(auth_client):
    body = signup(auth_client)
    assert body["user"]["email"] == ACCOUNT["email"] and body["user"]["ui_language"] == "ar"
    assert len(body["token"]) >= 40 and body["expires_at"]
    assert "set-cookie" not in auth_client.post("/api/v1/auth/token", json=ACCOUNT).headers


def test_the_token_opens_the_api_and_logout_revokes_it(auth_client, db):
    token = signup(auth_client)["token"]
    auth_client.cookies.clear()
    headers = {"Authorization": f"Bearer {token}"}
    assert auth_client.get("/api/v1/auth/me", headers=headers).json()["email"] == ACCOUNT["email"]
    assert auth_client.get("/api/v1/courses", headers=headers).status_code == 200
    # Only the hash is stored, as for the web cookie.
    stored = db.scalars(select(UserSession.token_hash)).all()
    assert token not in stored and len(stored) == 1

    assert auth_client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert auth_client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert db.scalar(select(func.count()).select_from(UserSession)) == 0


def test_wrong_password_and_bad_headers_are_refused(auth_client):
    signup(auth_client)
    auth_client.cookies.clear()
    r = auth_client.post("/api/v1/auth/token", json={**ACCOUNT, "password": "wrong password"})
    assert (r.status_code, r.json()["detail"]) == (401, "invalid_credentials")
    for value in ("Bearer", "Bearer short", "Basic abcdefghijklmnopqrstuvwxyz", "x" * 300):
        assert (
            auth_client.get("/api/v1/auth/me", headers={"Authorization": value}).status_code == 401
        )


def test_a_bearer_request_needs_no_origin_and_a_hostile_origin_is_still_blocked(auth_client):
    token = signup(auth_client)["token"]
    auth_client.cookies.clear()
    headers = {"Authorization": f"Bearer {token}"}
    path = f"/api/v1/summaries/{uuid.uuid4()}/exports"
    assert auth_client.post(path, headers=headers).status_code == 404  # signed in, no such summary
    r = auth_client.post(path, headers={**headers, "Origin": "https://evil.example"})
    assert r.status_code == 403


def test_token_login_shares_the_login_rate_limit(auth_client):
    signup(auth_client)
    bad = {**ACCOUNT, "password": "wrong password"}
    codes = [auth_client.post("/api/v1/auth/token", json=bad).status_code for _ in range(6)]
    assert codes[-1] == 429

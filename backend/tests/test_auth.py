"""Authentication flows against a real PostgreSQL database (spec §4.1, §10.1, §11.3)."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.security import hash_token
from app.models.user import PasswordResetToken, User, UserSession

COOKIE = get_settings().session_cookie_name
PASSWORD = "correct horse battery"


def register(client, email="amin@example.com", password=PASSWORD, language="fr"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": "Amin", "language": language},
    )


def reset_link_token(outbox) -> str:
    match = re.search(r"token=([\w-]+)", outbox.outbox[-1].text_body)
    assert match, "reset email must contain a token link"
    return match.group(1)


# --- Registration and login ------------------------------------------------------


def test_register_signs_in_and_sets_secure_cookie(auth_client):
    response = register(auth_client)
    assert response.status_code == 201
    assert response.json()["email"] == "amin@example.com"
    assert response.json()["ui_language"] == "fr"

    set_cookie = response.headers["set-cookie"].lower()
    assert f"{COOKIE}=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    me = auth_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["display_name"] == "Amin"


def test_register_stores_argon2_hash_and_language_preferences(auth_client, db):
    register(auth_client, language="ar")
    user = db.scalar(select(User))
    assert user.password_hash.startswith("$argon2")
    assert PASSWORD not in user.password_hash
    assert user.preferences.ui_language == "ar"
    assert user.preferences.summary_language == "ar"


def test_interface_language_is_kept_on_the_account(auth_client, db):
    register(auth_client, language="fr")
    r = auth_client.patch("/api/v1/auth/me", json={"ui_language": "ar"})
    assert r.status_code == 200 and r.json()["ui_language"] == "ar"
    # Another device, signing in later, gets it; the summary language does not move.
    auth_client.cookies.clear()
    login = auth_client.post(
        "/api/v1/auth/login", json={"email": "amin@example.com", "password": PASSWORD}
    )
    assert login.json()["ui_language"] == "ar" and login.json()["summary_language"] == "fr"


def test_interface_language_must_be_supported_and_signed_in(auth_client):
    body = {"ui_language": "ar"}
    assert auth_client.patch("/api/v1/auth/me", json=body).status_code == 401
    register(auth_client)
    assert auth_client.patch("/api/v1/auth/me", json={"ui_language": "xx"}).status_code == 422
    assert auth_client.get("/api/v1/auth/me").json()["ui_language"] == "fr"


def test_email_is_case_insensitive_and_unique(auth_client):
    assert register(auth_client, email="Amin@Example.com").status_code == 201
    again = register(auth_client, email="amin@example.COM")
    assert again.status_code == 409
    assert again.json()["detail"] == "email_taken"


def test_short_password_is_rejected(auth_client):
    assert register(auth_client, password="short").status_code == 422


def test_login_and_logout(auth_client):
    register(auth_client)
    auth_client.cookies.clear()
    assert auth_client.get("/api/v1/auth/me").status_code == 401

    login = auth_client.post(
        "/api/v1/auth/login", json={"email": "AMIN@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200
    assert auth_client.get("/api/v1/auth/me").status_code == 200

    assert auth_client.post("/api/v1/auth/logout").status_code == 204
    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_logout_revokes_the_session_server_side(auth_client, db):
    register(auth_client)
    stolen = auth_client.cookies[COOKIE]
    auth_client.post("/api/v1/auth/logout")
    # Replaying the old cookie value must not work any more.
    auth_client.cookies.set(COOKIE, stolen)
    assert auth_client.get("/api/v1/auth/me").status_code == 401
    assert db.scalar(select(UserSession)) is None


def test_wrong_password_and_unknown_email_get_the_same_answer(auth_client):
    register(auth_client)
    auth_client.cookies.clear()
    wrong = auth_client.post(
        "/api/v1/auth/login", json={"email": "amin@example.com", "password": "wrong password"}
    )
    unknown = auth_client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "invalid_credentials"}


def test_only_the_token_hash_is_stored(auth_client, db):
    register(auth_client)
    raw = auth_client.cookies[COOKIE]
    stored = db.scalar(select(UserSession))
    assert stored.token_hash == hash_token(raw)
    assert raw not in stored.token_hash


def test_expired_session_is_refused(auth_client, db):
    register(auth_client)
    db.execute(update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_login_is_rate_limited_per_email(auth_client):
    register(auth_client)
    auth_client.cookies.clear()
    bad = {"email": "amin@example.com", "password": "wrong password"}
    codes = [auth_client.post("/api/v1/auth/login", json=bad).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    # Even the right password is refused until the window ends.
    good = auth_client.post(
        "/api/v1/auth/login", json={"email": "amin@example.com", "password": PASSWORD}
    )
    assert good.status_code == 429
    assert int(good.headers["retry-after"]) > 0


# --- Password reset --------------------------------------------------------------


def test_forgot_password_gives_the_same_answer_for_unknown_emails(auth_client, outbox):
    register(auth_client)
    known = auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    unknown = auth_client.post("/api/v1/auth/password/forgot", json={"email": "no@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [m.to for m in outbox.outbox] == ["amin@example.com"]


def test_reset_email_is_in_the_users_language(auth_client, outbox):
    register(auth_client, language="ar")
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    message = outbox.outbox[-1]
    assert message.subject == "إعادة تعيين كلمة المرور"
    assert "/ar/reset-password?token=" in message.text_body
    assert 'dir="rtl"' in message.html_body


def test_full_reset_flow_and_single_use_link(auth_client, outbox, db):
    register(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    token = reset_link_token(outbox)
    new_password = "a brand new passphrase"

    first = auth_client.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": new_password}
    )
    assert first.status_code == 204

    # The link works only once (spec §11.3).
    second = auth_client.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": "another passphrase"}
    )
    assert second.status_code == 400
    assert second.json()["detail"] == "invalid_or_expired_token"

    # Every existing session was signed out; the new password works, the old one not.
    assert auth_client.get("/api/v1/auth/me").status_code == 401
    old = auth_client.post(
        "/api/v1/auth/login", json={"email": "amin@example.com", "password": PASSWORD}
    )
    assert old.status_code == 401
    new = auth_client.post(
        "/api/v1/auth/login", json={"email": "amin@example.com", "password": new_password}
    )
    assert new.status_code == 200


def test_requesting_a_new_link_retires_the_previous_one(auth_client, outbox):
    register(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    first = reset_link_token(outbox)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    response = auth_client.post(
        "/api/v1/auth/password/reset", json={"token": first, "password": "a brand new passphrase"}
    )
    assert response.status_code == 400


def test_expired_reset_link_is_refused(auth_client, outbox, db):
    register(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    token = reset_link_token(outbox)
    db.execute(
        update(PasswordResetToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    response = auth_client.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": "a brand new passphrase"}
    )
    assert response.status_code == 400


def test_reset_tokens_are_stored_hashed(auth_client, outbox, db):
    register(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "amin@example.com"})
    token = reset_link_token(outbox)
    stored = db.scalar(select(PasswordResetToken))
    assert stored.token_hash == hash_token(token)


# --- CSRF ------------------------------------------------------------------------


def test_cross_site_post_is_blocked(auth_client):
    response = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "amin@example.com", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "cross_origin_request_blocked"


def test_same_origin_post_is_allowed(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={"email": "amin@example.com", "password": PASSWORD},
        headers={"Origin": "http://localhost:3000", "Sec-Fetch-Site": "same-origin"},
    )
    assert response.status_code == 201

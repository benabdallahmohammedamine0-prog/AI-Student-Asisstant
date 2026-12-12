"""Account, session and password-reset logic (spec §4.1, §10.1; ADR 0007).

Routes stay thin: they validate input, apply rate limits and set cookies. Everything
that touches the database lives here so it can be tested without HTTP.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    burn_password_check,
    hash_password,
    hash_token,
    new_reset_token,
    new_session_token,
    verify_password,
)
from app.email.base import EmailMessage
from app.email.templates import password_reset_email
from app.models.enums import Language
from app.models.user import PasswordResetToken, User, UserPreferences, UserSession


class EmailAlreadyRegistered(Exception):
    pass


class InvalidResetToken(Exception):
    """Unknown, expired or already used. Never say which."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _now() -> datetime:
    return datetime.now(UTC)


# --- Accounts -------------------------------------------------------------------


def register_user(
    db: Session, *, email: str, password: str, display_name: str | None, language: Language
) -> User:
    user = User(
        email=normalize_email(email),
        password_hash=hash_password(password),
        display_name=(display_name or "").strip() or None,
    )
    # The interface language chosen at sign-up is also the first summary language;
    # the user can change either one independently later (spec §3.2).
    user.preferences = UserPreferences(ui_language=language, summary_language=language)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise EmailAlreadyRegistered from exc
    return user


def authenticate(db: Session, *, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        burn_password_check(password)  # same cost as a real check
        return None
    if not verify_password(password, user.password_hash) or not user.is_active:
        return None
    return user


# --- Sessions -------------------------------------------------------------------


@dataclass(frozen=True)
class NewSession:
    token: str  # raw value, goes into the cookie only
    expires_at: datetime


def create_session(
    db: Session, *, user: User, settings: Settings, user_agent: str | None
) -> NewSession:
    raw, digest = new_session_token()
    now = _now()
    expires_at = now + timedelta(days=settings.session_ttl_days)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=digest,
            expires_at=expires_at,
            last_used_at=now,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    db.commit()
    return NewSession(token=raw, expires_at=expires_at)


def user_for_session(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None:
        return None
    now = _now()
    if session.expires_at <= now:
        db.delete(session)
        db.commit()
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None
    # Record activity at most once an hour, to avoid a write on every request.
    if now - session.last_used_at > timedelta(hours=1):
        session.last_used_at = now
        db.commit()
    return user


def revoke_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
        db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))


# --- Password reset -------------------------------------------------------------


def request_password_reset(db: Session, *, email: str, settings: Settings) -> EmailMessage | None:
    """Create a reset token and return the email to send, or None for unknown emails.

    The caller answers the same way in both cases, so nobody can learn whether an
    address has an account.
    """
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or not user.is_active:
        return None

    now = _now()
    # Only the newest link works: older unused links are retired.
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw, digest = new_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=now + timedelta(minutes=settings.password_reset_ttl_minutes),
        )
    )
    db.commit()

    language = user.preferences.ui_language if user.preferences else Language.FR
    link = f"{settings.web_url.rstrip('/')}/{language.value}/reset-password?token={raw}"
    return password_reset_email(
        to=user.email,
        language=language,
        link=link,
        ttl_minutes=settings.password_reset_ttl_minutes,
    )


def reset_password(db: Session, *, token: str, new_password: str) -> User:
    now = _now()
    record = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_token(token))
        .with_for_update()  # two simultaneous submissions cannot both succeed
    )
    if record is None or record.used_at is not None or record.expires_at <= now:
        db.rollback()
        raise InvalidResetToken
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        db.rollback()
        raise InvalidResetToken

    record.used_at = now
    user.password_hash = hash_password(new_password)
    # Whoever knew the old password is signed out everywhere.
    revoke_all_sessions(db, user.id)
    db.commit()
    return user

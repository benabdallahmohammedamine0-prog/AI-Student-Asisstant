"""Accounts, preferences and password reset tokens."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, enum_column
from app.models.enums import Language, Theme


class User(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    preferences: Mapped["UserPreferences"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class UserPreferences(Timestamps, Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    ui_language: Mapped[Language] = mapped_column(
        enum_column(Language, name="ui_language"), default=Language.FR
    )
    summary_language: Mapped[Language] = mapped_column(
        enum_column(Language, name="summary_language"), default=Language.FR
    )
    theme: Mapped[Theme] = mapped_column(enum_column(Theme), default=Theme.SYSTEM)

    user: Mapped[User] = relationship(back_populates="preferences")


class PasswordResetToken(UUIDPrimaryKey, CreatedAt, Base):
    """Single-use, short-lived. Only the SHA-256 of the token is stored (spec §4.1)."""

    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSession(UUIDPrimaryKey, CreatedAt, Base):
    """Server-side login session (ADR 0007).

    The browser holds a random token in an HttpOnly cookie; only its SHA-256 is
    stored, so a database leak does not leak usable sessions. Logout deletes the row.
    """

    __tablename__ = "user_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(255))

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import Language, Theme

# NIST SP 800-63B: at least 8 characters, allow long passphrases, no composition rules.
Password = Field(min_length=8, max_length=128)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Password
    display_name: str | None = Field(default=None, max_length=120)
    language: Language = Language.FR


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Password


class CurrentUser(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str | None
    ui_language: Language
    summary_language: Language
    theme: Theme


class PreferencesUpdate(BaseModel):
    """Interface language only: each summary picks its own language (spec §3.2)."""

    ui_language: Language


class MessageResponse(BaseModel):
    detail: str


class TokenOut(BaseModel):
    """Mobile sign-in (ADR 0015): the same server session as the web cookie, as a token."""

    token: str
    expires_at: datetime
    user: CurrentUser

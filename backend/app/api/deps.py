"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.email.base import EmailProvider
from app.email.providers import get_email_provider
from app.models.user import User
from app.services.auth import user_for_session
from app.services.rate_limit import RateLimiter, get_rate_limiter

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Limiter = Annotated[RateLimiter, Depends(get_rate_limiter)]


def _email_provider() -> EmailProvider:
    return get_email_provider()


Mailer = Annotated[EmailProvider, Depends(_email_provider)]


def client_ip(request: Request) -> str:
    # Uvicorn rewrites request.client from X-Forwarded-For only for trusted proxies
    # (--forwarded-allow-ips), so this value cannot be spoofed by the browser.
    return request.client.host if request.client else "unknown"


def session_token(request: Request, settings: AppSettings) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(session_token)]) -> User:
    user = user_for_session(db, token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="not_authenticated")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]

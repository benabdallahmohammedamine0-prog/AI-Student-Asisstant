"""Email + password authentication (spec §4.1). No social login, by decision (§2).

Error responses carry a stable code in `detail` (e.g. "invalid_credentials"); the web
app turns codes into text in the user's language.
"""

from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status

from app.api.deps import (
    AppSettings,
    CurrentUserDep,
    DbSession,
    Limiter,
    Mailer,
    Storage,
    client_ip,
    enforce_limits,
    session_token,
)
from app.core.config import Settings
from app.models.user import User
from app.schemas.auth import (
    CurrentUser,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    PreferencesUpdate,
    RegisterRequest,
    ResetPasswordRequest,
    TokenOut,
)
from app.schemas.documents import DeleteAccountRequest
from app.services import auth as auth_service
from app.services import documents as documents_service
from app.services.rate_limit import (
    DELETE_ACCOUNT_PER_USER,
    FORGOT_PER_EMAIL,
    FORGOT_PER_IP,
    LOGIN_PER_EMAIL,
    LOGIN_PER_IP,
    REGISTER_PER_IP,
    RESET_PER_IP,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(
    response: Response, settings: Settings, token: str, expires_at: datetime
) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        expires=expires_at,
        httponly=True,  # unreachable from JavaScript, so an XSS cannot steal it
        secure=settings.session_cookie_secure,
        samesite="lax",  # not sent on cross-site POSTs (CSRF), still sent on links
        path="/",
    )


def _current_user_view(user: User) -> CurrentUser:
    prefs = user.preferences
    return CurrentUser(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        ui_language=prefs.ui_language,
        summary_language=prefs.summary_language,
        theme=prefs.theme,
    )


@router.post("/register", response_model=CurrentUser, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
) -> CurrentUser:
    enforce_limits(limiter, [(REGISTER_PER_IP, client_ip(request))])
    try:
        user = auth_service.register_user(
            db,
            email=body.email,
            password=body.password,
            display_name=body.display_name,
            language=body.language,
        )
    except auth_service.EmailAlreadyRegistered as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="email_taken") from exc

    session = auth_service.create_session(
        db, user=user, settings=settings, user_agent=request.headers.get("user-agent")
    )
    _set_session_cookie(response, settings, session.token, session.expires_at)
    return _current_user_view(user)


@router.post("/login", response_model=CurrentUser)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
) -> CurrentUser:
    email = auth_service.normalize_email(body.email)
    enforce_limits(limiter, [(LOGIN_PER_IP, client_ip(request)), (LOGIN_PER_EMAIL, email)])

    user = auth_service.authenticate(db, email=email, password=body.password)
    if user is None:
        # Same answer for "no such account" and "wrong password".
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_credentials")

    session = auth_service.create_session(
        db, user=user, settings=settings, user_agent=request.headers.get("user-agent")
    )
    _set_session_cookie(response, settings, session.token, session.expires_at)
    return _current_user_view(user)


@router.post("/token", response_model=TokenOut)
def login_for_token(
    body: LoginRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
) -> TokenOut:
    """Mobile sign-in: same checks and limits as /login, the token comes in the body."""
    email = auth_service.normalize_email(body.email)
    enforce_limits(limiter, [(LOGIN_PER_IP, client_ip(request)), (LOGIN_PER_EMAIL, email)])
    user = auth_service.authenticate(db, email=email, password=body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_credentials")
    session = auth_service.create_session(
        db, user=user, settings=settings, user_agent=request.headers.get("user-agent")
    )
    return TokenOut(
        token=session.token, expires_at=session.expires_at, user=_current_user_view(user)
    )


@router.post("/token/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register_for_token(
    body: RegisterRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
) -> TokenOut:
    """Mobile sign-up: same checks and limits as /register, the token comes in the body."""
    enforce_limits(limiter, [(REGISTER_PER_IP, client_ip(request))])
    try:
        user = auth_service.register_user(
            db,
            email=body.email,
            password=body.password,
            display_name=body.display_name,
            language=body.language,
        )
    except auth_service.EmailAlreadyRegistered as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="email_taken") from exc
    session = auth_service.create_session(
        db, user=user, settings=settings, user_agent=request.headers.get("user-agent")
    )
    return TokenOut(
        token=session.token, expires_at=session.expires_at, user=_current_user_view(user)
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession, settings: AppSettings) -> None:
    auth_service.revoke_session(db, session_token(request, settings))
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )


@router.get("/me", response_model=CurrentUser)
def me(user: CurrentUserDep) -> CurrentUser:
    return _current_user_view(user)


@router.patch("/me", response_model=CurrentUser)
def update_me(body: PreferencesUpdate, db: DbSession, user: CurrentUserDep) -> CurrentUser:
    """Keep the interface language on the account, so every device follows it."""
    user.preferences.ui_language = body.ui_language
    db.commit()
    return _current_user_view(user)


@router.post(
    "/password/forgot", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED
)
def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    background: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
    limiter: Limiter,
    mailer: Mailer,
) -> MessageResponse:
    email = auth_service.normalize_email(body.email)
    enforce_limits(limiter, [(FORGOT_PER_IP, client_ip(request)), (FORGOT_PER_EMAIL, email)])

    message = auth_service.request_password_reset(db, email=email, settings=settings)
    if message is not None:
        # Sent after the response, so response time does not reveal whether the
        # account exists.
        background.add_task(mailer.send, message)
    return MessageResponse(detail="reset_email_sent_if_account_exists")


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    body: ResetPasswordRequest, request: Request, db: DbSession, limiter: Limiter
) -> None:
    enforce_limits(limiter, [(RESET_PER_IP, client_ip(request))])
    try:
        auth_service.reset_password(db, token=body.token, new_password=body.password)
    except auth_service.InvalidResetToken as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="invalid_or_expired_token") from exc


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccountRequest,
    response: Response,
    db: DbSession,
    storage: Storage,
    settings: AppSettings,
    limiter: Limiter,
    user: CurrentUserDep,
) -> None:
    """Right to erasure (spec §10.1). The password is asked again: a stolen session
    alone must not be enough to wipe an account."""
    enforce_limits(limiter, [(DELETE_ACCOUNT_PER_USER, str(user.id))])
    try:
        documents_service.delete_account(db, storage, user, password=body.password)
    except documents_service.WrongPassword:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="wrong_password") from None
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )

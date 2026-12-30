from threading import Lock
from time import monotonic

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi import Depends
from fastapi import HTTPException

from sqlalchemy.orm import Session

from backend.database.session import get_db

from backend.models.auth_models import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    ForgotPasswordRequest,
    PasswordResetRequest,
)

from backend.services.recovery_mail import mail_settings
from backend.services.password_reset import change_password, deliver_recovery
from backend.services.auth_service import (
    register_user,
    login_user
)

from backend.security.auth_dependencies import (
    get_current_user
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post("/register")
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):

    try:

        register_user(
            db=db,
            name=request.name,
            email=request.email,
            password=request.password
        )

        return {
            "status": "success",
            "message": "User registered successfully."
        }

    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):

    try:

        token = login_user(
            db=db,
            email=request.email,
            password=request.password
        )

        return TokenResponse(
            access_token=token
        )

    except Exception as e:

        raise HTTPException(
            status_code=401,
            detail=str(e)
        )


@router.get("/me")
def me(
    user=Depends(get_current_user)
):

    return {
        "logged_in_user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }


# Per-worker backstop in addition to the database cooldown for each account.
_windows: dict[str, tuple[float, int]] = {}
_window_lock = Lock()


def _limit_recovery(request: Request):
    host = request.client.host if request.client else "unknown"
    now = monotonic()
    with _window_lock:
        deadline, count = _windows.get(host, (0, 0))
        if now >= deadline:
            deadline, count = now + 600, 0
        if len(_windows) >= 4096:
            for key in [key for key, (expiry, _) in _windows.items() if expiry <= now]:
                del _windows[key]
        if count >= 20 or (host not in _windows and len(_windows) >= 4096):
            raise HTTPException(status_code=429, detail="Too many attempts. Try again in 10 minutes.")
        _windows[host] = deadline, count + 1


@router.post("/forgot-password", status_code=202, dependencies=[Depends(_limit_recovery)])
def forgot_password(request: ForgotPasswordRequest, tasks: BackgroundTasks):
    # Local recovery requires a trusted terminal. Never return a code from HTTP.
    try:
        settings = mail_settings()
    except Exception:
        raise HTTPException(status_code=503, detail="Email delivery is unavailable. Contact the administrator.") from None
    if settings is None:
        return {"delivery": "local"}
    tasks.add_task(deliver_recovery, request.email, settings)
    return {"delivery": "email"}


@router.post("/reset-password", dependencies=[Depends(_limit_recovery)])
def reset_password(request: PasswordResetRequest, db: Session = Depends(get_db)):
    password = request.password
    if len(password) < 12 or len(password.encode()) > 72 or "\x00" in password:
        raise HTTPException(status_code=400, detail="Use at least 12 characters and at most 72 UTF-8 bytes.")
    code = request.code.strip()
    if len(code) != 32 or not change_password(db, request.email, code, password):
        raise HTTPException(status_code=400, detail="Invalid or expired reset code. Check your email and code.")
    return {"status": "success"}

"""One-time recovery codes for email delivery or local administrator handoff."""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.session import SessionLocal
from backend.models.password_reset import PasswordReset
from backend.models.user import User
from backend.security.hashing import hash_password
from backend.services.recovery_mail import MailSettings

LIFETIME = timedelta(minutes=15)
COOLDOWN = timedelta(minutes=1)
logger = logging.getLogger(__name__)


def _digest(code: str, user: User) -> str:
    # A separate password change also invalidates an outstanding code.
    return hashlib.sha256(f"{user.id}:{user.password_hash}:{code}".encode()).hexdigest()


def _lock_user(db: Session, email: str):
    return db.scalar(select(User).where(User.email == email).with_for_update())


def issue_code(db: Session, email: str) -> str | None:
    user = _lock_user(db, email)
    if user is None:
        return None
    now = datetime.utcnow()
    pending = db.get(PasswordReset, user.id)
    if pending and now - pending.issued_at < COOLDOWN:
        return None
    if not pending:
        pending = PasswordReset(user_id=user.id)
        db.add(pending)
    code = secrets.token_urlsafe(24)
    pending.digest = _digest(code, user)
    pending.issued_at = now
    return code


def change_password(db: Session, email: str, code: str, password: str) -> bool:
    # Both issuance and redemption lock the same PostgreSQL row until commit.
    user = _lock_user(db, email)
    if user is None:
        return False
    pending = db.get(PasswordReset, user.id)
    if not pending or datetime.utcnow() - pending.issued_at >= LIFETIME:
        return False
    if not secrets.compare_digest(pending.digest, _digest(code, user)):
        return False
    user.password_hash = hash_password(password)
    db.delete(pending)
    db.commit()
    return True


def send_code(email: str, code: str, settings: MailSettings):
    settings.send(
        email,
        "Fake Detection System password reset",
        f"Enter this code on the password reset page within 15 minutes:\n\n{code}\n\n"
        "If you did not request a reset, ignore this message. Do not share this code.",
    )


def deliver_recovery(email: str, settings: MailSettings):
    # Run after the HTTP response. Never log the code, credentials or recipient.
    try:
        with SessionLocal.begin() as db:
            code = issue_code(db, email)
        if code:
            send_code(email, code, settings)
    except Exception as exc:
        logger.error("Password reset delivery failed (%s). Check database and SMTP settings.",
                     type(exc).__name__)

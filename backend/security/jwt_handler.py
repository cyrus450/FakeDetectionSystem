import hmac
import os
import secrets
from datetime import datetime, timedelta

from jose import JWTError
from jose import jwt

# For local one-process development, a restart signs out existing sessions.
# Set a shared, persistent secret in the environment for multiple workers.
SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or secrets.token_urlsafe(48)

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 60


def session_tag(password_hash: str) -> str:
    """Invalidate earlier sessions on password changes without exposing the hash."""
    return hmac.digest(SECRET_KEY.encode(), f"session:{password_hash}".encode(), "sha256").hex()


def create_access_token(data: dict):

    to_encode = data.copy()

    expire = datetime.utcnow() + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update(
        {"exp": expire}
    )

    return jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def decode_access_token(token: str):

    try:

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        return payload

    except JWTError:

        return None
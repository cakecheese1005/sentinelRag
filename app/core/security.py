"""Password hashing and JWT handling."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings

JWT_ALGORITHM = "HS256"

# Checked when the username does not exist, so that unknown and known usernames
# take the same time to reject.
_DUMMY_HASH = bcrypt.hashpw(b"unused-password", bcrypt.gensalt())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    stored_hash = password_hash.encode() if password_hash else _DUMMY_HASH
    matches = bcrypt.checkpw(password.encode(), stored_hash)
    return matches and password_hash is not None


def create_access_token(user_id: int) -> str:
    """The token carries identity only. The role is read from the database."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret_key.get_secret_value(), JWT_ALGORITHM)


def decode_access_token(token: str) -> int:
    """Return the user ID, or raise jwt.InvalidTokenError."""
    claims = jwt.decode(
        token,
        get_settings().jwt_secret_key.get_secret_value(),
        algorithms=[JWT_ALGORITHM],  # fixed list: the token's own "alg" is not trusted
        options={"require": ["sub", "exp"]},
    )
    try:
        return int(claims["sub"])
    except ValueError:
        raise jwt.InvalidTokenError("Subject is not a user ID") from None

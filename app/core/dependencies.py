"""FastAPI dependencies that establish who is calling."""

import logging
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.database import get_db
from app.db.models import Role, User
from app.security import audit

logger = logging.getLogger(__name__)

DbSession = Annotated[Session, Depends(get_db)]
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized() -> AppError:
    # One message for every cause, so a caller cannot probe why a token failed.
    return AppError(
        401,
        "not_authenticated",
        "Missing, invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise _unauthorized()
    try:
        user_id = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError as exc:
        # Server log only: anonymous callers must not be able to fill the audit table.
        logger.warning("Rejected token: %s", type(exc).__name__)
        raise _unauthorized() from None
    user = db.get(User, user_id)
    if user is None:
        logger.warning("Rejected token: user no longer exists")
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(request: Request, db: DbSession, user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        audit.record(
            db, audit.ACCESS_DENIED, user.id, method=request.method, path=request.url.path
        )
        raise AppError(403, "forbidden", "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]

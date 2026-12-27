from fastapi import APIRouter, Depends, Request

from app.config import get_settings
from app.core.dependencies import CurrentUser, DbSession
from app.core.rate_limit import rate_limiter
from app.db.models import Role, User
from app.db.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services import auth_service


def limit_by_ip(request: Request) -> None:
    """Slows password guessing, and stops bcrypt being used to burn CPU."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth:{client_ip}", get_settings().auth_requests_per_minute)


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
    dependencies=[Depends(limit_by_ip)],
)
def register(body: RegisterRequest, db: DbSession) -> User:
    return auth_service.create_user(db, body.username, body.password, Role.EMPLOYEE)


@router.post("/login", dependencies=[Depends(limit_by_ip)])
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    return TokenResponse(
        access_token=auth_service.login(db, body.username, body.password),
        expires_in_seconds=get_settings().access_token_minutes * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> User:
    return user

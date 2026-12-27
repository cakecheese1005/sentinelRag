"""Pydantic request and response schemas."""

from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def _check_password_bytes(password: str) -> str:
    # bcrypt only accepts 72 bytes, and non-ASCII characters use more than one.
    if len(password.encode()) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return password


def _mark_as_utc(value: datetime) -> datetime:
    # SQLite drops the timezone; every stored timestamp is UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9_.-]{3,32}$"),
]
UtcDatetime = Annotated[datetime, AfterValidator(_mark_as_utc)]


class RequestModel(BaseModel):
    # Unknown fields are errors, so sending "role": "admin" fails loudly.
    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(RequestModel):
    username: Username
    password: Annotated[str, Field(min_length=12), AfterValidator(_check_password_bytes)]


class LoginRequest(RequestModel):
    username: Username
    password: Annotated[str, Field(min_length=1), AfterValidator(_check_password_bytes)]


class UserResponse(ResponseModel):
    id: int
    username: str
    role: str


class TokenResponse(ResponseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int


class DocumentResponse(ResponseModel):
    id: str
    filename: str
    page_count: int
    indexed_chunks: int
    quarantined_chunks: int
    created_at: UtcDatetime


class PermissionRequest(RequestModel):
    username: Username


class ChatRequest(RequestModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
    ]
    document_id: Annotated[str, Field(max_length=36)] | None = Field(
        default=None, description="Optional: search only this document"
    )


class Citation(ResponseModel):
    document_id: str
    filename: str
    page: int
    quote: str


class ChatResponse(ResponseModel):
    answered: bool
    answer: str
    citations: list[Citation]


class AuditLogResponse(ResponseModel):
    id: int
    created_at: UtcDatetime
    event: str
    user_id: int | None
    details: dict[str, Any]

"""Security event log, stored in SQLite.

Callers pass IDs, counts and rule names. Never pass passwords, tokens, API keys,
question text or document text.
"""

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog

logger = logging.getLogger(__name__)

USER_REGISTERED = "user_registered"
LOGIN_SUCCESS = "login_success"
LOGIN_FAILED = "login_failed"
DOCUMENT_UPLOADED = "document_uploaded"
DOCUMENT_UPLOAD_REJECTED = "document_upload_rejected"
DOCUMENT_INJECTION_DETECTED = "document_injection_detected"
DOCUMENT_DELETED = "document_deleted"
DOCUMENT_ACCESSED = "document_accessed"
PERMISSION_GRANTED = "permission_granted"
PERMISSION_REVOKED = "permission_revoked"
PROMPT_INJECTION_BLOCKED = "prompt_injection_blocked"
ACCESS_DENIED = "access_denied"
LLM_REQUEST_FAILED = "llm_request_failed"
ANSWER_REJECTED = "answer_rejected"


def record(db: Session, event: str, user_id: int | None, **details: Any) -> None:
    """Write one event and commit it.

    This commits the session, so call it only after the main change has been
    committed or rolled back.
    """
    db.add(AuditLog(event=event, user_id=user_id, details=details))
    db.commit()
    logger.info("audit event=%s user_id=%s details=%s", event, user_id, details)
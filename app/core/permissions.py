"""The single place that decides which documents a user may read."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentPermission, Role, User


def get_authorized_documents(db: Session, user: User) -> list[Document]:
    """Admins see every document; employees see only those granted to them.

    Runs on every request, so granting or revoking takes effect immediately.
    """
    query = select(Document).order_by(Document.created_at.desc())
    if user.role != Role.ADMIN:
        query = query.join(DocumentPermission).where(DocumentPermission.user_id == user.id)
    return list(db.scalars(query))

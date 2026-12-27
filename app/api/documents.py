from fastapi import APIRouter, UploadFile

from app.config import get_settings
from app.core.dependencies import AdminUser, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.permissions import get_authorized_documents
from app.db.models import Document
from app.db.schemas import DocumentResponse, PermissionRequest
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
def upload(file: UploadFile, db: DbSession, admin: AdminUser) -> Document:
    max_bytes = get_settings().max_upload_bytes
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise AppError(413, "file_too_large", f"The file is larger than {max_bytes} bytes")
    filename = document_service.clean_filename(file.filename)
    return document_service.upload_document(db, admin, filename, file.content_type, content)


@router.get("", response_model=list[DocumentResponse])
def list_documents(db: DbSession, user: CurrentUser) -> list[Document]:
    return get_authorized_documents(db, user)


@router.delete("/{document_id}", status_code=204)
def delete(document_id: str, db: DbSession, admin: AdminUser) -> None:
    document_service.delete_document(db, admin, document_id)


@router.post("/{document_id}/permissions", status_code=204)
def grant(document_id: str, body: PermissionRequest, db: DbSession, admin: AdminUser) -> None:
    document_service.grant_access(db, admin, document_id, body.username)


@router.delete("/{document_id}/permissions/{username}", status_code=204)
def revoke(document_id: str, username: str, db: DbSession, admin: AdminUser) -> None:
    document_service.revoke_access(db, admin, document_id, username.lower())

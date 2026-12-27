from fastapi import APIRouter

from app.config import get_settings
from app.core.dependencies import CurrentUser, DbSession
from app.core.rate_limit import rate_limiter
from app.db.schemas import ChatRequest, ChatResponse
from app.services.chat_service import answer_question

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/query")
def query(body: ChatRequest, db: DbSession, user: CurrentUser) -> ChatResponse:
    rate_limiter.check(f"query:{user.id}", get_settings().queries_per_minute)
    return answer_question(db, user, body.question, body.document_id)

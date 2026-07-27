"""Phase 2 — Chat (RAG) endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import RagServiceDep
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, service: RagServiceDep) -> ChatResponse:
    """Answer a natural-language question grounded in the user's todos.

    Returns the answer plus the source todos it was based on. If AI is not
    configured (no API key), this responds with 503 via the AIUnavailableError
    handler.
    """
    return await service.answer(payload.question)

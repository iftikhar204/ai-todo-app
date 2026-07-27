"""Generic AI generation endpoint (Groq / Llama)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import AiServiceDep
from app.schemas.ai import AiGenerateRequest, AiGenerateResponse

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/generate", response_model=AiGenerateResponse)
async def generate(payload: AiGenerateRequest, service: AiServiceDep) -> AiGenerateResponse:
    """Generate free-form text from a prompt.

    Returns 503 if Groq is not configured, 429 on rate limits, 504 on timeout,
    and 502 for other upstream failures.
    """
    text = await service.generate(payload.prompt)
    return AiGenerateResponse(response=text)

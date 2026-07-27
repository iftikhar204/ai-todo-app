"""Application AI service — generic Groq-powered text generation.

Backs the ``POST /api/v1/ai/generate`` endpoint. Thin by design: it delegates
to ``LlmService`` (Groq/Llama) so error handling and client management live in
one place. RAG "chat with your tasks" is handled separately by ``RagService``.
"""

from __future__ import annotations

from app.core.config import Settings, settings
from app.services.llm_service import LlmService


class AiService:
    def __init__(
        self,
        *,
        llm_service: LlmService | None = None,
        config: Settings | None = None,
    ) -> None:
        self._settings = config or settings
        self._llm = llm_service or LlmService(self._settings)

    async def generate(self, prompt: str) -> str:
        """Generate free-form text from a prompt using Groq/Llama."""
        return await self._llm.generate(prompt)


async def generate_ai_response(prompt: str) -> str:
    """Functional convenience wrapper mirroring the simple service contract."""
    return await AiService().generate(prompt)

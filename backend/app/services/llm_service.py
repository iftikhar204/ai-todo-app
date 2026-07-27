"""LLM text generation via Groq (Llama models).

Wraps the async Groq SDK client. Used for both the RAG "generate" step
(``complete``) and the generic ``/ai/generate`` endpoint (``generate``).

All provider failure modes are translated into clean domain errors so the API
returns meaningful status codes instead of raw 500s:
  * missing / invalid key  -> 503 ai_unavailable
  * rate limit             -> 429 rate_limited
  * timeout                -> 504 upstream_timeout
  * connection / 5xx       -> 502 upstream_error
"""

from __future__ import annotations

from app.core.config import Settings, settings
from app.core.errors import (
    AIUnavailableError,
    RateLimitedError,
    UpstreamError,
    UpstreamTimeoutError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class LlmService:
    def __init__(self, config: Settings | None = None) -> None:
        self._settings = config or settings
        self._client = None  # lazily constructed AsyncGroq

    @property
    def enabled(self) -> bool:
        return bool(self._settings.groq_api_key)

    def _get_client(self):
        if not self.enabled:
            raise AIUnavailableError(
                "Generation requires GROQ_API_KEY to be configured."
            )
        if self._client is None:
            from groq import AsyncGroq

            self._client = AsyncGroq(
                api_key=self._settings.groq_api_key,
                timeout=self._settings.groq_timeout_seconds,
                max_retries=self._settings.groq_max_retries,
            )
        return self._client

    async def complete(self, *, system: str | None, user: str) -> str:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        return await self._chat(messages)

    async def generate(self, prompt: str) -> str:
        return await self._chat([{"role": "user", "content": prompt}])

    async def _chat(self, messages: list[dict[str, str]]) -> str:
        client = self._get_client()

        # Imported here so the module (and tests) don't require groq at import.
        import groq

        try:
            resp = await client.chat.completions.create(
                model=self._settings.groq_model,
                messages=messages,
                temperature=self._settings.llm_temperature,
            )
        except groq.AuthenticationError as exc:
            logger.error("Groq authentication failed: %s", exc)
            raise AIUnavailableError("Invalid Groq API key.") from exc
        except groq.RateLimitError as exc:
            logger.warning("Groq rate limit: %s", exc)
            raise RateLimitedError(
                "Groq rate limit exceeded. Please retry shortly."
            ) from exc
        except groq.APITimeoutError as exc:
            logger.warning("Groq timeout: %s", exc)
            raise UpstreamTimeoutError("The Groq request timed out.") from exc
        except groq.APIConnectionError as exc:
            logger.warning("Groq connection error: %s", exc)
            raise UpstreamError("Could not reach the Groq API.") from exc
        except groq.APIStatusError as exc:
            logger.error("Groq API error %s: %s", exc.status_code, exc)
            raise UpstreamError(
                f"Groq returned an error (status {exc.status_code})."
            ) from exc

        content = resp.choices[0].message.content
        return (content or "").strip()

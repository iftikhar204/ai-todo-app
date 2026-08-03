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

from typing import Any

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

    def _inject_current_time(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # Clone messages to avoid mutating the caller's list
        cloned_messages = [dict(m) for m in messages]
        
        from datetime import datetime
        now = datetime.now()
        day = now.strftime("%d").lstrip("0")
        hour = now.strftime("%I").lstrip("0")
        minute = now.strftime("%M")
        ampm = now.strftime("%p")
        current_time_str = f"Current time is {now.strftime('%A, %b')} {day}, {now.strftime('%Y')}, {hour}:{minute} {ampm}."
        
        # Look for system message in messages
        system_idx = -1
        for idx, msg in enumerate(cloned_messages):
            if msg.get("role") == "system":
                system_idx = idx
                break
        
        if system_idx != -1:
            system_msg = cloned_messages[system_idx].copy()
            content = system_msg.get("content", "")
            system_msg["content"] = f"{content}\n\n{current_time_str}" if content else current_time_str
            cloned_messages[system_idx] = system_msg
        else:
            cloned_messages.insert(0, {"role": "system", "content": current_time_str})
            
        return cloned_messages

    async def complete(self, *, system: str | None, user: str) -> str:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        return await self._chat(messages)

    async def generate(self, prompt: str) -> str:
        return await self._chat([{"role": "user", "content": prompt}])

    async def complete_with_tools(
        self, *, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Any:
        """Return the provider message for one tool-calling turn."""
        client = self._get_client()
        import groq

        injected_messages = self._inject_current_time(messages)

        try:
            response = await client.chat.completions.create(
                model=self._settings.groq_model,
                messages=injected_messages,
                tools=tools,
                tool_choice="auto",
                # Task planning is sequential: a file must be based on the
                # result of list_todos, not a parallel speculative call.
                parallel_tool_calls=False,
                temperature=self._settings.llm_temperature,
            )
            return response.choices[0].message
        except groq.AuthenticationError as exc:
            raise AIUnavailableError("Invalid Groq API key.") from exc
        except groq.RateLimitError as exc:
            raise RateLimitedError("Groq rate limit exceeded. Please retry shortly.") from exc
        except groq.APITimeoutError as exc:
            raise UpstreamTimeoutError("The Groq request timed out.") from exc
        except groq.APIConnectionError as exc:
            raise UpstreamError("Could not reach the Groq API.") from exc
        except groq.APIStatusError as exc:
            raise UpstreamError(f"Groq returned an error (status {exc.status_code}).") from exc

    async def _chat(self, messages: list[dict[str, str]]) -> str:
        client = self._get_client()

        # Imported here so the module (and tests) don't require groq at import.
        import groq

        injected_messages = self._inject_current_time(messages)

        try:
            resp = await client.chat.completions.create(
                model=self._settings.groq_model,
                messages=injected_messages,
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

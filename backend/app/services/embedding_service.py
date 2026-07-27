"""Embedding generation (the "chunk" + "embed" steps of the RAG loop).

Groq does not offer an embeddings API, so embeddings are produced by a **local**
sentence-transformers model (default: all-MiniLM-L6-v2, 384 dims). This needs no
API key and keeps retrieval working offline. The model is loaded once per
process and cached; encoding runs in a worker thread so it never blocks the
async event loop.

The class is easy to subclass/replace in tests (see ``tests/fakes.py``).
"""

from __future__ import annotations

from datetime import date
from typing import Any

import anyio

from app.core.config import Settings, settings
from app.core.errors import AIUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


_MODEL_CACHE: dict[str, Any] = {}


def load_embedding_model(model_name: str) -> Any:
    """Load (and cache) a SentenceTransformer model by name.

    Calling this at startup pre-loads the model so no request pays the cost
    of downloading and initialising the transformer pipeline.
    """
    if model_name not in _MODEL_CACHE:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading local embedding model: %s", model_name)
        _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
    return _MODEL_CACHE[model_name]


class EmbeddingService:
    def __init__(self, config: Settings | None = None) -> None:
        self._settings = config or settings

    @property
    def enabled(self) -> bool:
        # Local embeddings are always available in principle (no API key).
        return True

    def build_document(
        self,
        *,
        title: str,
        description: str | None,
        tags: list[str] | None,
        due_date: date | None = None,
        status: str | None = None,
    ) -> str:
        """Turn a todo into a single text unit suitable for embedding.

        Chunking choice matters (Phase 2 lesson): we include the title,
        description, tags, due_date and status with light labels so semantically
        similar todos cluster well and time/status-sensitive queries (e.g.
        "overdue", "what's done?") can match.
        """
        parts = [f"Title: {title}"]
        if description:
            parts.append(f"Description: {description}")
        if tags:
            parts.append(f"Tags: {', '.join(tags)}")
        if due_date:
            parts.append(f"Due: {due_date.isoformat()}")
        if status:
            parts.append(f"Status: {status}")
        return "\n".join(parts)

    async def embed(self, text: str) -> list[float]:
        """Embed a single piece of text, returning the raw vector."""
        vectors = await self.embed_batch([text])
        return vectors[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        model = self._get_model()

        def _encode() -> list[list[float]]:
            # normalize_embeddings=True -> unit vectors, ideal for cosine search.
            arr = model.encode(texts, normalize_embeddings=True)
            return [row.tolist() for row in arr]

        return await anyio.to_thread.run_sync(_encode)

    def _get_model(self) -> Any:
        try:
            return load_embedding_model(self._settings.embedding_model)
        except Exception as exc:  # noqa: BLE001
            raise AIUnavailableError(
                f"Local embedding model '{self._settings.embedding_model}' "
                f"could not be loaded: {exc}"
            ) from exc


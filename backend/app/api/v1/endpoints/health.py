"""Health / readiness endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import SessionDep
from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(session: SessionDep) -> dict:
    """Liveness + DB connectivity + whether Phase 2 (AI) is configured."""
    db_ok = True
    try:
        await session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "generation": {
            "provider": "groq",
            "model": settings.groq_model,
            "enabled": settings.ai_enabled,
        },
        "embeddings": {
            "provider": "local",
            "model": settings.embedding_model,
            "dim": settings.embedding_dim,
        },
        "environment": settings.environment,
    }

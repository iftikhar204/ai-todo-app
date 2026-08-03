"""Application factory and wiring.

Assembles the FastAPI app: logging, CORS, exception handlers, and the v1 router.
Kept small on purpose — all the real work lives in the layers below.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.services.embedding_service import load_embedding_model

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(
        "Starting %s v%s (env=%s, ai_enabled=%s)",
        settings.app_name,
        __version__,
        settings.environment,
        settings.ai_enabled,
    )

    # Pre-load the embedding model at startup so it's ready for every request.
    # Loading is CPU-bound (transformer pipeline + tokenizer init) and only
    # needs to happen once; subsequent requests reuse the cached model.
    try:
        load_embedding_model(settings.embedding_model)
        logger.info("Embedding model loaded successfully: %s", settings.embedding_model)
    except Exception:
        logger.exception(
            "Failed to pre-load embedding model '%s'. Embeddings will be "
            "unavailable until the container is restarted.",
            settings.embedding_model,
        )

    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "AI-Powered Todo API. Phase 1: layered todo CRUD. "
            "Phase 2: RAG 'chat with your tasks'. Phase 3: guarded todo agent."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router)

    @app.get("/", tags=["root"])
    async def root() -> dict:
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()

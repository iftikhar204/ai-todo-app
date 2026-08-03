"""Aggregate router for API v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import agents, ai, chat, health, todos

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(todos.router)
api_router.include_router(chat.router)
api_router.include_router(ai.router)
api_router.include_router(agents.router)

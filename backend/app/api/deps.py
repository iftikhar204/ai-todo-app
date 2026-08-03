"""FastAPI dependency wiring.

Keeps construction of services out of the endpoint bodies so handlers stay thin
and services stay easy to swap in tests.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.services.ai_service import AiService
from app.services.agent_service import AgentService
from app.services.rag_service import RagService
from app.services.todo_service import TodoService

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_todo_service(session: SessionDep) -> TodoService:
    return TodoService(session)


def get_rag_service(session: SessionDep) -> RagService:
    return RagService(session)


def get_ai_service() -> AiService:
    return AiService()


def get_agent_service(session: SessionDep) -> AgentService:
    return AgentService(session)


TodoServiceDep = Annotated[TodoService, Depends(get_todo_service)]
RagServiceDep = Annotated[RagService, Depends(get_rag_service)]
AiServiceDep = Annotated[AiService, Depends(get_ai_service)]
AgentServiceDep = Annotated[AgentService, Depends(get_agent_service)]

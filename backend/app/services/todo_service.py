"""Business logic for todos.

Owns the unit of work (commit/rollback) and orchestrates the repository plus —
for Phase 2 — the embedding sync. Embedding failures never block a CRUD write:
the todo is the source of truth, the embedding is derived and best-effort.
"""

from __future__ import annotations

import math
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.logging import get_logger
from app.models.todo import Todo
from app.repositories.embedding_repository import TodoEmbeddingRepository
from app.repositories.todo_repository import TodoFilter, TodoRepository
from app.schemas.todo import TodoCreate, TodoUpdate
from app.services.embedding_service import EmbeddingService

logger = get_logger(__name__)


class TodoService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self._session = session
        self._todos = TodoRepository(session)
        self._embeddings = TodoEmbeddingRepository(session)
        self._embedder = embedding_service or EmbeddingService()

    # ---- Phase 1: CRUD -------------------------------------------------

    async def list_todos(
        self,
        *,
        filters: TodoFilter,
        sort: str,
        descending: bool,
        page: int,
        page_size: int,
    ) -> tuple[list[Todo], int]:
        offset = (page - 1) * page_size
        items = await self._todos.list(
            filters=filters,
            sort=sort,
            descending=descending,
            limit=page_size,
            offset=offset,
        )
        total = await self._todos.count(filters=filters)
        return items, total

    async def get_todo(self, todo_id: uuid.UUID) -> Todo:
        todo = await self._todos.get(todo_id)
        if todo is None:
            raise NotFoundError(f"Todo {todo_id} not found")
        return todo

    async def create_todo(self, payload: TodoCreate) -> Todo:
        todo = Todo(
            title=payload.title,
            description=payload.description,
            due_date=payload.due_date,
            status=payload.status,
            priority=payload.priority,
            tags=payload.tags,
        )
        todo = await self._todos.add(todo)
        await self._sync_embedding(todo)
        await self._session.commit()
        await self._session.refresh(todo)
        return todo

    async def update_todo(self, todo_id: uuid.UUID, payload: TodoUpdate) -> Todo:
        todo = await self.get_todo(todo_id)

        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(todo, field, value)

        await self._session.flush()

        # Re-embed only when embedded content could have changed.
        if data.keys() & {"title", "description", "tags", "due_date", "status"}:
            await self._sync_embedding(todo)

        await self._session.commit()
        await self._session.refresh(todo)
        return todo

    async def delete_todo(self, todo_id: uuid.UUID) -> None:
        todo = await self.get_todo(todo_id)
        # The embedding row is cascade-deleted by the FK.
        await self._todos.delete(todo)
        await self._session.commit()

    # ---- Phase 2: embedding sync --------------------------------------

    async def _sync_embedding(self, todo: Todo) -> None:
        """Keep the todo's stored vector in sync. Best-effort by design."""
        if not self._embedder.enabled:
            return
        try:
            content = self._embedder.build_document(
                title=todo.title,
                description=todo.description,
                tags=todo.tags,
                due_date=todo.due_date,
                status=todo.status.value,
            )
            vector = await self._embedder.embed(content)
            if not _is_valid_vector(vector):
                logger.warning("Skipping embedding for %s: invalid vector", todo.id)
                return
            await self._embeddings.upsert(
                todo_id=todo.id, content=content, vector=vector
            )
        except Exception as exc:  # noqa: BLE001 - never fail a write on embeddings
            logger.warning("Embedding sync failed for todo %s: %s", todo.id, exc)


def _is_valid_vector(vector: list[float]) -> bool:
    return bool(vector) and all(math.isfinite(x) for x in vector)

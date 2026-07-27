"""Data access for todo embeddings + the pgvector similarity search."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo import Todo, TodoEmbedding


@dataclass(slots=True)
class ScoredTodo:
    todo: Todo
    similarity: float  # cosine similarity in [-1, 1]; higher is closer


class TodoEmbeddingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_todo(self, todo_id: uuid.UUID) -> TodoEmbedding | None:
        stmt = select(TodoEmbedding).where(TodoEmbedding.todo_id == todo_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert(
        self, *, todo_id: uuid.UUID, content: str, vector: list[float]
    ) -> TodoEmbedding:
        existing = await self.get_by_todo(todo_id)
        if existing is None:
            existing = TodoEmbedding(todo_id=todo_id, content=content, embedding=vector)
            self._session.add(existing)
        else:
            existing.content = content
            existing.embedding = vector
        await self._session.flush()
        return existing

    async def delete_by_todo(self, todo_id: uuid.UUID) -> None:
        existing = await self.get_by_todo(todo_id)
        if existing is not None:
            await self._session.delete(existing)
            await self._session.flush()

    async def search(
        self, *, query_vector: list[float], limit: int
    ) -> list[ScoredTodo]:
        """Top-k todos by cosine similarity to the query vector.

        pgvector's ``<=>`` gives cosine *distance*; similarity = 1 - distance.
        We join back to the todo so callers get the full row plus its score.
        """
        distance = TodoEmbedding.embedding.cosine_distance(query_vector)
        stmt = (
            select(Todo, distance.label("distance"))
            .join(TodoEmbedding, TodoEmbedding.todo_id == Todo.id)
            .order_by(distance.asc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        scored: list[ScoredTodo] = []
        for todo, dist in result.all():
            scored.append(ScoredTodo(todo=todo, similarity=1.0 - float(dist)))
        return scored

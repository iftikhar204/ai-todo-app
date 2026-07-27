"""Data access for todos. All SQL for the todos table lives here.

The repository speaks in ORM objects and primitive filters; it has no knowledge
of HTTP or business rules. It does not commit — the service owns the unit of
work — but it flushes when it needs generated values (ids, timestamps).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import TodoPriority, TodoStatus
from app.models.todo import Todo


@dataclass(slots=True)
class TodoFilter:
    status: TodoStatus | None = None
    priority: TodoPriority | None = None
    tag: str | None = None


# Whitelist of sortable columns -> (column, default direction handled by caller).
_SORTABLE = {
    "created_at": Todo.created_at,
    "updated_at": Todo.updated_at,
    "due_date": Todo.due_date,
    "priority": Todo.priority,
    "status": Todo.status,
    "title": Todo.title,
}


class TodoRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _apply_filters(self, stmt, filters: TodoFilter):
        if filters.status is not None:
            stmt = stmt.where(Todo.status == filters.status)
        if filters.priority is not None:
            stmt = stmt.where(Todo.priority == filters.priority)
        if filters.tag:
            # Postgres array containment: the tag is one of the todo's tags.
            stmt = stmt.where(Todo.tags.any(filters.tag))
        return stmt

    async def list(
        self,
        *,
        filters: TodoFilter,
        sort: str = "created_at",
        descending: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Todo]:
        column = _SORTABLE.get(sort, Todo.created_at)
        order = column.desc() if descending else column.asc()

        stmt = self._apply_filters(select(Todo), filters)
        # Stable secondary sort so pagination is deterministic.
        stmt = stmt.order_by(order, Todo.id.asc()).limit(limit).offset(offset)

        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def count(self, *, filters: TodoFilter) -> int:
        stmt = self._apply_filters(select(func.count(Todo.id)), filters)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def get(self, todo_id: uuid.UUID) -> Todo | None:
        return await self._session.get(Todo, todo_id)

    async def add(self, todo: Todo) -> Todo:
        self._session.add(todo)
        await self._session.flush()
        await self._session.refresh(todo)
        return todo

    async def delete(self, todo: Todo) -> None:
        await self._session.delete(todo)
        await self._session.flush()

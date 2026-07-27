"""
Phase 1 — Todo CRUD endpoints.

Responsibilities:
- Receive HTTP requests
- Validate input
- Call service layer
- Return API responses

No business logic.
No SQL queries.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import TodoServiceDep
from app.models.enums import TodoPriority, TodoStatus
from app.repositories.todo_repository import TodoFilter

from app.schemas.todo import (
    TodoCreate,
    TodoListResponse,
    TodoRead,
    TodoUpdate,
)


router = APIRouter(
    prefix="/todos",
    tags=["Todos"],
)


# Sorting options
SortField = Literal[
    "created_at",
    "updated_at",
    "due_date",
    "priority",
    "status",
    "title",
]


SortDirection = Literal[
    "asc",
    "desc",
]


# ============================================================
# GET ALL TODOS
# ============================================================

@router.get(
    "",
    response_model=TodoListResponse,
)
async def list_todos(
    service: TodoServiceDep,

    status_filter: Annotated[
        TodoStatus | None,
        Query(alias="status")
    ] = None,

    priority: TodoPriority | None = None,

    tag: str | None = None,

    sort: SortField = "created_at",

    order: SortDirection = "desc",

    page: Annotated[
        int,
        Query(ge=1)
    ] = 1,

    page_size: Annotated[
        int,
        Query(ge=1, le=100)
    ] = 20,

) -> TodoListResponse:
    """
    Get todos with filtering,
    sorting and pagination.
    """


    filters = TodoFilter(
        status=status_filter,
        priority=priority,
        tag=tag,
    )


    todos, total = await service.list_todos(
        filters=filters,
        sort=sort,
        descending=(order == "desc"),
        page=page,
        page_size=page_size,
    )


    return TodoListResponse(
        items=[
            TodoRead.model_validate(todo)
            for todo in todos
        ],
        total=total,
        page=page,
        page_size=page_size,
    )



# ============================================================
# CREATE TODO
# ============================================================

@router.post(
    "",
    response_model=TodoRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_todo(
    payload: TodoCreate,
    service: TodoServiceDep,
) -> TodoRead:
    """
    Create new todo.
    """


    todo = await service.create_todo(payload)


    return TodoRead.model_validate(todo)



# ============================================================
# GET SINGLE TODO
# ============================================================

@router.get(
    "/{todo_id}",
    response_model=TodoRead,
)
async def get_todo(
    todo_id: uuid.UUID,
    service: TodoServiceDep,
) -> TodoRead:
    """
    Get todo by ID.
    """


    todo = await service.get_todo(todo_id)


    return TodoRead.model_validate(todo)



# ============================================================
# UPDATE TODO
# ============================================================

@router.patch(
    "/{todo_id}",
    response_model=TodoRead,
)
async def update_todo(
    todo_id: uuid.UUID,
    payload: TodoUpdate,
    service: TodoServiceDep,
) -> TodoRead:
    """
    Update existing todo.
    """


    todo = await service.update_todo(
        todo_id,
        payload,
    )


    return TodoRead.model_validate(todo)



# ============================================================
# DELETE TODO
# ============================================================

@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_todo(
    todo_id: uuid.UUID,
    service: TodoServiceDep,
) -> Response:
    """
    Delete todo.
    """


    await service.delete_todo(todo_id)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

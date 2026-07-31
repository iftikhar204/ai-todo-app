"""
Pydantic request/response schemas for todos.

Responsibilities:
- Validate incoming API data
- Normalize fields
- Define API response contracts

No database logic here.
"""

from __future__ import annotations

import uuid

from datetime import date, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models.enums import TodoPriority, TodoStatus



# -----------------------------
# Shared title validation
# -----------------------------

TitleStr = Annotated[
    str,
    Field(
        min_length=1,
        max_length=200,
    ),
]

DescriptionStr = Annotated[
    str,
    Field(max_length=5_000),
]

TagStr = Annotated[
    str,
    Field(max_length=50),
]



# -----------------------------
# Tag normalization
# -----------------------------

def normalize_tags(
    tags: list[str] | None,
) -> list[str]:

    if not tags:
        return []

    seen: set[str] = set()
    result: list[str] = []

    for raw in tags:

        tag = raw.strip()

        if tag and tag.lower() not in seen:

            seen.add(tag.lower())
            result.append(tag)

    return result



# =====================================================
# BASE TODO SCHEMA
# =====================================================

class TodoBase(BaseModel):

    title: TitleStr

    description: DescriptionStr | None = None

    due_date: date | None = None

    status: TodoStatus = TodoStatus.todo

    priority: TodoPriority = TodoPriority.medium

    tags: list[TagStr] = Field(default_factory=list, max_length=20)


    model_config = ConfigDict(
        validate_assignment=True
    )


    @field_validator("title")
    @classmethod
    def validate_title(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "title must not be blank"
            )

        return value



    @field_validator("tags")
    @classmethod
    def validate_tags(
        cls,
        value: list[str],
    ) -> list[str]:

        return normalize_tags(value)



# =====================================================
# CREATE TODO
# =====================================================

class TodoCreate(TodoBase):
    """
    POST /todos payload.
    """

    due_date: date



# =====================================================
# UPDATE TODO
# =====================================================

class TodoUpdate(BaseModel):
    """
    PATCH /todos/{id}

    All fields optional because this is
    a partial update.
    """


    title: TitleStr | None = None

    description: DescriptionStr | None = None

    due_date: date | None = None

    status: TodoStatus | None = None

    priority: TodoPriority | None = None

    tags: list[TagStr] | None = Field(default=None, max_length=20)



    model_config = ConfigDict(
        validate_assignment=True
    )



    @field_validator("title")
    @classmethod
    def validate_title(
        cls,
        value: str | None,
    ) -> str | None:

        if value is None:
            raise ValueError("title must not be null")


        value = value.strip()


        if not value:
            raise ValueError(
                "title must not be blank"
            )


        return value



    @field_validator("tags")
    @classmethod
    def validate_tags(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:

        if value is None:
            raise ValueError("tags must not be null; use an empty list to remove tags")

        return normalize_tags(value)

    @field_validator("due_date")
    @classmethod
    def validate_due_date(
        cls,
        value: date | None,
    ) -> date | None:
        if value is None:
            raise ValueError("due_date must not be null")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "TodoUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self



# =====================================================
# RESPONSE SCHEMA
# =====================================================

class TodoRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )


    id: uuid.UUID

    title: str

    description: str | None = None

    due_date: date | None = None

    status: TodoStatus

    priority: TodoPriority

    tags: list[str] = Field(
        default_factory=list
    )

    created_at: datetime

    updated_at: datetime



# =====================================================
# PAGINATION RESPONSE
# =====================================================

class TodoListResponse(BaseModel):
    """
    GET /todos response.
    """

    items: list[TodoRead]

    total: int

    page: int

    page_size: int

"""Pydantic schemas for the Phase 2 chat (RAG) endpoint."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: Annotated[str, Field(min_length=1, max_length=1000)]

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


class ChatSource(BaseModel):
    """A todo that grounded the answer, with its retrieval score."""

    todo_id: uuid.UUID
    title: str
    similarity: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]

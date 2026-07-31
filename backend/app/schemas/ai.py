"""Schemas for the generic AI generation endpoint."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class AiGenerateRequest(BaseModel):
    prompt: Annotated[str, Field(min_length=1, max_length=4000)]

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("prompt must not be blank")
        return value


class AiGenerateResponse(BaseModel):
    response: str

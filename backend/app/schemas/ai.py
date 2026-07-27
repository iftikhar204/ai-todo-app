"""Schemas for the generic AI generation endpoint."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field


class AiGenerateRequest(BaseModel):
    prompt: Annotated[str, Field(min_length=1, max_length=4000)]


class AiGenerateResponse(BaseModel):
    response: str

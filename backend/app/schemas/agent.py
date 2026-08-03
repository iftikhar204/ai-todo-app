"""Request and response contracts for the Phase 3 todo agent."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field, field_validator


class AgentRunRequest(BaseModel):
    goal: Annotated[str, Field(min_length=1, max_length=2_000)]
    confirm_destructive: bool = False

    @field_validator("goal")
    @classmethod
    def validate_goal(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("goal must not be blank")
        return value


class AgentAction(BaseModel):
    tool: str
    arguments: dict[str, Any]
    status: str
    result: str


class AgentFile(BaseModel):
    name: str
    url: str


class AgentRunResponse(BaseModel):
    answer: str
    actions: list[AgentAction]
    files: list[AgentFile] = Field(default_factory=list)
    confirmation_required: bool = False
    stopped_reason: str | None = None

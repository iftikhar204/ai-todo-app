"""Shared enums for the todo domain."""

from __future__ import annotations

import enum


class TodoStatus(str, enum.Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class TodoPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"

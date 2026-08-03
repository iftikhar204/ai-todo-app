"""Phase 3: a small, guarded tool-calling agent for the todo workspace.

The model only chooses tools; this service owns validation, database writes,
file-system boundaries, iteration limits, and the delete confirmation gate.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError as PydanticValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.errors import NotFoundError, ValidationError
from app.models.enums import TodoPriority, TodoStatus
from app.repositories.todo_repository import TodoFilter
from app.schemas.agent import AgentAction, AgentFile, AgentRunRequest, AgentRunResponse
from app.schemas.todo import TodoCreate, TodoUpdate
from app.services.llm_service import LlmService
from app.services.todo_service import TodoService

_SYSTEM_PROMPT = """You are Clarity's task-planning agent. Accomplish the user's goal
by using the supplied tools when needed. You may chain tools, but never claim an action
completed unless the tool result says it did. For plans, standups, or summaries, first
use list_todos and then use write_file with Markdown based only on those real results.
Keep the final response short and useful. Deleting a todo requires confirmation; explain
that confirmation is required if the delete tool reports it. Do not invent todo IDs."""


class ListTodosArgs(BaseModel):
    status: TodoStatus | None = None
    priority: TodoPriority | None = None
    tag: str | None = Field(default=None, max_length=50)


class TodoIdArgs(BaseModel):
    todo_id: uuid.UUID


class UpdateTodoArgs(TodoIdArgs):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5_000)
    due_date: date | None = None
    status: TodoStatus | None = None
    priority: TodoPriority | None = None
    tags: list[str] | None = Field(default=None, max_length=20)


class WriteFileArgs(BaseModel):
    filename: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=20_000)


_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {"type": "function", "function": {"name": "list_todos", "description": "Read the user's current todos. Use this before writing a plan, standup, or summary.", "parameters": {"type": "object", "properties": {"status": {"type": "string", "enum": ["todo", "in_progress", "done"]}, "priority": {"type": "string", "enum": ["low", "medium", "high"]}, "tag": {"type": "string"}}, "additionalProperties": False}}},
    {"type": "function", "function": {"name": "create_todo", "description": "Create a new todo. A due_date in YYYY-MM-DD is required by this app.", "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}, "due_date": {"type": "string", "format": "date"}, "status": {"type": "string", "enum": ["todo", "in_progress", "done"]}, "priority": {"type": "string", "enum": ["low", "medium", "high"]}, "tags": {"type": "array", "items": {"type": "string"}}}, "required": ["title", "due_date"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "update_todo", "description": "Update one or more fields on an existing todo.", "parameters": {"type": "object", "properties": {"todo_id": {"type": "string", "format": "uuid"}, "title": {"type": "string"}, "description": {"type": "string"}, "due_date": {"type": "string", "format": "date"}, "status": {"type": "string", "enum": ["todo", "in_progress", "done"]}, "priority": {"type": "string", "enum": ["low", "medium", "high"]}, "tags": {"type": "array", "items": {"type": "string"}}}, "required": ["todo_id"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "mark_done", "description": "Mark an existing todo as done.", "parameters": {"type": "object", "properties": {"todo_id": {"type": "string", "format": "uuid"}}, "required": ["todo_id"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "write_file", "description": "Write a Markdown daily plan, standup note, or todo summary. Files are stored in the safe generated folder.", "parameters": {"type": "object", "properties": {"filename": {"type": "string", "description": "A simple .md filename, e.g. tuesday-plan.md"}, "content": {"type": "string"}}, "required": ["filename", "content"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "delete_todo", "description": "Permanently delete a todo. This destructive operation needs explicit user confirmation.", "parameters": {"type": "object", "properties": {"todo_id": {"type": "string", "format": "uuid"}}, "required": ["todo_id"], "additionalProperties": False}}},
]


class AgentService:
    def __init__(self, session: AsyncSession, *, llm_service: LlmService | None = None, config: Settings | None = None) -> None:
        self._settings = config or settings
        self._todos = TodoService(session)
        self._llm = llm_service or LlmService(self._settings)

    async def run(self, payload: AgentRunRequest) -> AgentRunResponse:
        today = date.today()
        tomorrow = today + timedelta(days=1)
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    f"{_SYSTEM_PROMPT}\n\n"
                    f"Today is {today.strftime('%A')}, {today.isoformat()}. "
                    f"Tomorrow is {tomorrow.strftime('%A')}, {tomorrow.isoformat()}. "
                    "When creating a todo requested for tomorrow, use the exact "
                    "Tomorrow's date above in due_date (YYYY-MM-DD), and use its "
                    "weekday name in any plan title or filename."
                ),
            },
            {"role": "user", "content": payload.goal},
        ]
        actions: list[AgentAction] = []
        files: list[AgentFile] = []
        has_listed_todos = False

        for _ in range(self._settings.agent_max_iterations):
            assistant = await self._llm.complete_with_tools(messages=messages, tools=_TOOL_SCHEMAS)
            assistant_message = assistant.model_dump(exclude_none=True)
            messages.append(assistant_message)
            calls = assistant_message.get("tool_calls", [])
            if not calls:
                answer = assistant_message.get("content") or "I completed the requested task."
                answer = self._normalize_tomorrow_weekday(answer, payload.goal)
                return AgentRunResponse(answer=answer, actions=actions, files=files)

            listed_this_turn = False
            for call in calls:
                function = call.get("function", {})
                name = function.get("name", "unknown")
                try:
                    parsed_arguments = json.loads(function.get("arguments") or "{}")
                    # A no-filter list_todos call is sometimes emitted as JSON null.
                    # Its schema has only optional fields, so treat that as {}.
                    if parsed_arguments is None and name == "list_todos":
                        parsed_arguments = {}
                    if not isinstance(parsed_arguments, dict):
                        raise ValueError("Tool arguments must be a JSON object.")
                    arguments = parsed_arguments
                except (json.JSONDecodeError, ValueError):
                    arguments = {}
                    result: dict[str, Any] = {
                        "ok": False,
                        "error": "Tool arguments must be a JSON object.",
                    }
                    actions.append(AgentAction(tool=name, arguments=arguments, status="failed", result=result["error"]))
                else:
                    if name == "write_file" and not has_listed_todos:
                        result, file = {
                            "ok": False,
                            "error": "Call list_todos successfully first, then write the file using its returned todos.",
                        }, None
                    else:
                        arguments = self._resolve_goal_dates(name, arguments, payload.goal)
                        result, file = await self._execute(name, arguments, payload.confirm_destructive)
                    actions.append(AgentAction(tool=name, arguments=arguments, status="completed" if result.get("ok") else "failed", result=self._action_text(result)))
                    if file:
                        files.append(file)
                    if name == "list_todos" and result.get("ok"):
                        listed_this_turn = True

                messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, default=str)})
                if result.get("confirmation_required"):
                    return AgentRunResponse(
                        answer="I need your explicit confirmation before deleting that todo. Run the same goal again with confirmation enabled.",
                        actions=actions,
                        files=files,
                        confirmation_required=True,
                        stopped_reason="confirmation_required",
                    )
            # Tool results are only visible to the model on its next turn.
            # Do not allow a parallel write_file call to skip that grounding step.
            has_listed_todos = has_listed_todos or listed_this_turn

        return AgentRunResponse(
            answer="I stopped because the agent reached its safety limit before finishing. Review the completed actions and try a more specific goal.",
            actions=actions,
            files=files,
            stopped_reason="max_iterations_reached",
        )

    async def _execute(self, name: str, raw: dict[str, Any], confirmed: bool) -> tuple[dict[str, Any], AgentFile | None]:
        try:
            if name == "list_todos":
                args = ListTodosArgs.model_validate(raw)
                todos, total = await self._todos.list_todos(filters=TodoFilter(**args.model_dump()), sort="due_date", descending=False, page=1, page_size=100)
                return {"ok": True, "total": total, "todos": [self._todo_data(todo) for todo in todos]}, None
            if name == "create_todo":
                todo = await self._todos.create_todo(TodoCreate.model_validate(raw))
                return {"ok": True, "todo": self._todo_data(todo)}, None
            if name == "update_todo":
                args = UpdateTodoArgs.model_validate(raw)
                changes = args.model_dump(exclude={"todo_id"}, exclude_none=True)
                if not changes:
                    raise ValidationError("update_todo needs at least one field to change")
                todo = await self._todos.update_todo(args.todo_id, TodoUpdate.model_validate(changes))
                return {"ok": True, "todo": self._todo_data(todo)}, None
            if name == "mark_done":
                args = TodoIdArgs.model_validate(raw)
                todo = await self._todos.update_todo(args.todo_id, TodoUpdate(status=TodoStatus.done))
                return {"ok": True, "todo": self._todo_data(todo)}, None
            if name == "write_file":
                args = WriteFileArgs.model_validate(raw)
                path = self._safe_file_path(args.filename)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(args.content.strip() + "\n", encoding="utf-8")
                return {"ok": True, "file": path.name}, AgentFile(name=path.name, url=f"/api/v1/agents/files/{path.name}")
            if name == "delete_todo":
                args = TodoIdArgs.model_validate(raw)
                if not confirmed:
                    return {"ok": False, "confirmation_required": True, "message": f"Deletion of todo {args.todo_id} needs explicit confirmation."}, None
                await self._todos.delete_todo(args.todo_id)
                return {"ok": True, "deleted_todo_id": str(args.todo_id)}, None
            return {"ok": False, "error": f"Unknown tool '{name}'."}, None
        except (PydanticValidationError, ValidationError) as exc:
            return {"ok": False, "error": f"Invalid tool input: {exc}"}, None
        except NotFoundError as exc:
            return {"ok": False, "error": exc.message}, None
        except Exception as exc:  # tool failures are reported to the model, never hidden
            return {"ok": False, "error": f"Tool failed: {exc}"}, None

    def _safe_file_path(self, filename: str) -> Path:
        safe_name = Path(filename).name
        if safe_name != filename or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\.md", safe_name):
            raise ValidationError("filename must be a simple Markdown filename ending in .md")
        root = Path(self._settings.agent_output_dir).resolve()
        path = (root / safe_name).resolve()
        if root not in path.parents:
            raise ValidationError("file path must stay inside the generated folder")
        return path

    @staticmethod
    def _resolve_goal_dates(name: str, arguments: dict[str, Any], goal: str) -> dict[str, Any]:
        """Resolve unambiguous relative dates before a database write.

        LLMs do not inherently know the deployment date. The prompt supplies it,
        and this final guard guarantees the common "tomorrow" reminder case is
        persisted with the server's actual next calendar day.
        """
        if not re.search(r"\btomorrow\b", goal, re.IGNORECASE):
            return arguments

        resolved = dict(arguments)
        tomorrow = date.today() + timedelta(days=1)
        if name in {"create_todo", "update_todo"} and (name == "create_todo" or "due_date" in resolved):
            resolved["due_date"] = tomorrow.isoformat()
        if name == "write_file" and isinstance(resolved.get("filename"), str):
            # Preserve the user's file naming style, while replacing an LLM's
            # incorrect weekday (e.g. wednesday-plan.md) with the real tomorrow.
            weekdays = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
            resolved["filename"] = re.sub(
                weekdays,
                tomorrow.strftime("%A").lower(),
                resolved["filename"],
                flags=re.IGNORECASE,
            )
            if isinstance(resolved.get("content"), str):
                # A plan title is normally the first line containing a weekday.
                # Fix that heading without altering later todo descriptions.
                lines = resolved["content"].splitlines()
                for index, line in enumerate(lines):
                    if re.search(weekdays, line, re.IGNORECASE):
                        lines[index] = re.sub(
                            weekdays,
                            tomorrow.strftime("%A"),
                            line,
                            flags=re.IGNORECASE,
                        )
                        break
                resolved["content"] = "\n".join(lines)
        return resolved

    @staticmethod
    def _normalize_tomorrow_weekday(text: str, goal: str) -> str:
        if not re.search(r"\btomorrow\b", goal, re.IGNORECASE):
            return text
        weekdays = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
        return re.sub(
            weekdays,
            (date.today() + timedelta(days=1)).strftime("%A"),
            text,
            flags=re.IGNORECASE,
        )

    @staticmethod
    def _todo_data(todo: Any) -> dict[str, Any]:
        return {"id": str(todo.id), "title": todo.title, "description": todo.description, "due_date": str(todo.due_date) if todo.due_date else None, "status": todo.status.value, "priority": todo.priority.value, "tags": todo.tags}

    @staticmethod
    def _action_text(result: dict[str, Any]) -> str:
        if result.get("ok"):
            return "Completed"
        return str(result.get("error") or result.get("message") or "Tool did not complete")

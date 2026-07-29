"""The RAG orchestration: retrieve → augment → generate.

Given a natural-language question about the user's todos, this:
  1. embeds the question,
  2. runs a pgvector similarity search (retrieve),
  3. filters by a relevance threshold,
  4. injects the retrieved todos into a grounded prompt (augment),
  5. asks the LLM to answer using ONLY that context (generate),
  6. returns the answer plus the source todos so retrieval is debuggable.

Hybrid enhancement:
  - Semantic search alone cannot handle time-based queries (e.g. "overdue")
    because the embedding model doesn't understand date arithmetic.
  - When the question matches known time/status patterns we also run a direct
    database query and merge the results before passing them to the LLM.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.logging import get_logger
from app.models.enums import TodoStatus
from app.models.todo import Todo
from app.repositories.embedding_repository import ScoredTodo, TodoEmbeddingRepository
from app.schemas.chat import ChatResponse, ChatSource
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LlmService

logger = get_logger(__name__)

_SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions about the user's todo list. "
    "Answer ONLY using the todos provided in the context below. "
    "If the context does not contain enough information to answer, say you don't have "
    "anything on that — do not invent tasks, dates, or details. "
    "When the user asks about overdue, upcoming, done, in-progress, due today, "
    "or any other list-style query, list ALL matching tasks from the context "
    "with their due dates and statuses — do not omit any. "
    "For specific questions about a particular task, be precise and include "
    "relevant details like description, due date, priority, and tags. "
    "Refer to todos by their title."
)

_NO_CONTEXT_ANSWER = (
    "I don't have anything on that in your todos."
)


# ── helpers: direct database queries for time/status patterns ─────────────


async def _fetch_overdue_todos(session: AsyncSession) -> list[Todo]:
    """Return todos whose due_date is before today and status is not 'done'."""
    today = date.today()
    stmt = (
        select(Todo)
        .where(Todo.due_date.isnot(None))
        .where(Todo.due_date < today)
        .where(Todo.status != TodoStatus.done)
        .order_by(Todo.due_date.asc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_todos_by_status(session: AsyncSession, status: TodoStatus) -> list[Todo]:
    """Return all todos with the given status."""
    stmt = (
        select(Todo)
        .where(Todo.status == status)
        .order_by(Todo.due_date.asc().nullslast(), Todo.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_due_today(session: AsyncSession) -> list[Todo]:
    """Return todos due today."""
    today = date.today()
    stmt = (
        select(Todo)
        .where(Todo.due_date == today)
        .order_by(Todo.priority.desc(), Todo.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_due_within_days(session: AsyncSession, days: int) -> list[Todo]:
    """Return todos due within the next *days* days (upcoming)."""
    today = date.today()
    cutoff = today + timedelta(days=days)
    stmt = (
        select(Todo)
        .where(Todo.due_date.isnot(None))
        .where(Todo.due_date.between(today, cutoff))
        .order_by(Todo.due_date.asc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


# ── main service class ────────────────────────────────────────────────────


class RagService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        embedding_service: EmbeddingService | None = None,
        llm_service: LlmService | None = None,
        config: Settings | None = None,
    ) -> None:
        self._session = session
        self._settings = config or settings
        self._embeddings = TodoEmbeddingRepository(session)
        self._embedder = embedding_service or EmbeddingService(self._settings)
        self._llm = llm_service or LlmService(self._settings)

    async def answer(self, question: str) -> ChatResponse:
        # 1. Embed the question.
        query_vector = await self._embedder.embed(question)

        # 2. Retrieve top-k candidate todos via semantic search.
        candidates = await self._embeddings.search(
            query_vector=query_vector, limit=self._settings.rag_top_k
        )

        # 3. Relevance threshold — better to say "nothing" than to guess.
        relevant: list[ScoredTodo] = [
            c for c in candidates if c.similarity >= self._settings.rag_relevance_threshold
        ]

        # 4. Time-aware fallback — the embedding model (sentence-transformers)
        #    doesn't understand date arithmetic, so "overdue" won't match a
        #    todo with "Due: 2024-01-15" via semantic search alone.  We detect
        #    time/status-sensitive patterns and run direct SQL queries to
#    supplement the semantic results.
        # Note: re.IGNORECASE is used inside _gather_direct_hits, so no .lower() needed
        direct_hits = await self._gather_direct_hits(question)

        if direct_hits:
            existing_ids = {c.todo.id for c in relevant}
            for hit in direct_hits:
                if hit.todo.id not in existing_ids:
                    relevant.append(hit)
                    existing_ids.add(hit.todo.id)

        # 5. If still nothing, return the "no context" answer.
        if not relevant:
            return ChatResponse(answer=_NO_CONTEXT_ANSWER, sources=[])

        # 6 + 7. Augment and generate.
        prompt = self._build_prompt(question, relevant)
        answer = await self._llm.complete(system=_SYSTEM_PROMPT, user=prompt)

        # 8. Return grounded answer with its sources.
        sources = [
            ChatSource(
                todo_id=c.todo.id,
                title=c.todo.title,
                similarity=round(c.similarity, 4),
            )
            for c in relevant
        ]
        return ChatResponse(answer=answer, sources=sources)

    # ── pattern detection ────────────────────────────────────────────────

    async def _gather_direct_hits(self, question: str) -> list[ScoredTodo]:
        """Run direct DB queries based on the detected time/status pattern."""
        scored: list[ScoredTodo] = []

        # Overdue: due_date < today and status != 'done'
        if re.search(
            r"\boverdue\b|\bpast\s*due\b|\blate\b|\bover\s*due\b|\be?xpired\b",
            question,
            re.IGNORECASE,
        ):
            todos = await _fetch_overdue_todos(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Done / completed / finished
        if re.search(r"\b(done|completed|finished)\b", question, re.IGNORECASE):
            todos = await _fetch_todos_by_status(self._session, TodoStatus.done)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # In-progress / pending
        if re.search(r"\b(in\s*progress|pending|not\s*done|working\s*on)\b", question, re.IGNORECASE):
            todos = await _fetch_todos_by_status(self._session, TodoStatus.in_progress)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Due today
        if re.search(r"\bdue\s*today\b", question, re.IGNORECASE):
            todos = await _fetch_due_today(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Upcoming / this week
        if re.search(
            r"\bupcoming\b|\bthis\s*week\b|\bdue\s*(this\s*week|soon)\b",
            question,
            re.IGNORECASE,
        ):
            todos = await _fetch_due_within_days(self._session, 7)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        return scored

    # ── prompt builder ───────────────────────────────────────────────────

    def _build_prompt(self, question: str, scored: list[ScoredTodo]) -> str:
        lines: list[str] = ["Context — the user's relevant todos:\n"]
        for i, c in enumerate(scored, start=1):
            t = c.todo
            lines.append(f"[{i}] {t.title}")
            if t.description:
                lines.append(f"    description: {t.description}")
            lines.append(f"    status: {t.status.value}, priority: {t.priority.value}")
            if t.due_date:
                lines.append(f"    due: {t.due_date.isoformat()}")
            if t.tags:
                lines.append(f"    tags: {', '.join(t.tags)}")
            lines.append("")
        lines.append(f"Question: {question}")
        return "\n".join(lines)

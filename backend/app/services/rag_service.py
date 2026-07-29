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

Supported direct-hit patterns (in addition to semantic search):
  - overdue / past due / late / expired
  - done / completed / finished
  - in progress / pending / not done / working on
  - todo / not started / backlog
  - due today
  - due tomorrow
  - due this week / upcoming / due soon
  - due this month
  - due in next N days
  - high / medium / low priority
  - tag-based queries (tagged X / with tag X / label X)
  - no due date / without due date
  - list all / show all / all tasks / total tasks / how many / count
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.logging import get_logger
from app.models.enums import TodoPriority, TodoStatus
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
    "Today's date is provided in the context — use it for time-relative reasoning "
    "(e.g. determining if a task is overdue, due today, due tomorrow, etc.). "
    "When the user asks about overdue, upcoming, done, in-progress, due today, "
    "or any other list-style query, list ALL matching tasks from the context "
    "with their due dates and statuses — do not omit any. "
    "When asked to count or summarize, use ALL tasks in the context and give an "
    "exact number — do not estimate or guess. "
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


async def _fetch_todos_by_priority(session: AsyncSession, priority: TodoPriority) -> list[Todo]:
    """Return all todos with the given priority."""
    stmt = (
        select(Todo)
        .where(Todo.priority == priority)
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


async def _fetch_due_tomorrow(session: AsyncSession) -> list[Todo]:
    """Return todos due tomorrow."""
    tomorrow = date.today() + timedelta(days=1)
    stmt = (
        select(Todo)
        .where(Todo.due_date == tomorrow)
        .order_by(Todo.priority.desc(), Todo.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_all_todos(session: AsyncSession) -> list[Todo]:
    """Return all todos for 'list all' / 'total' / 'count' type queries."""
    stmt = (
        select(Todo)
        .order_by(Todo.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_due_within_days(session: AsyncSession, days: int) -> list[Todo]:
    """Return todos due within the next *days* days (upcoming), including today."""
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


async def _fetch_due_this_month(session: AsyncSession) -> list[Todo]:
    """Return todos due this calendar month."""
    today = date.today()
    # Last day of current month
    if today.month == 12:
        end_of_month = date(today.year + 1, 1, 1) - timedelta(days=1)
    else:
        end_of_month = date(today.year, today.month + 1, 1) - timedelta(days=1)
    start_of_month = date(today.year, today.month, 1)
    stmt = (
        select(Todo)
        .where(Todo.due_date.isnot(None))
        .where(Todo.due_date.between(start_of_month, end_of_month))
        .order_by(Todo.due_date.asc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_no_due_date(session: AsyncSession) -> list[Todo]:
    """Return todos that have no due date set."""
    stmt = (
        select(Todo)
        .where(Todo.due_date.is_(None))
        .order_by(Todo.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _fetch_todos_by_tag(session: AsyncSession, tag: str) -> list[Todo]:
    """Return todos that contain the given tag."""
    stmt = (
        select(Todo)
        .where(Todo.tags.any(tag))
        .order_by(Todo.due_date.asc().nullslast(), Todo.created_at.desc())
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
        # 1. Detect intent to determine the retrieval strategy.
        is_aggregate = _is_aggregate_query(question)

        # 2. Time-aware direct hits — run targeted DB queries based on patterns.
        direct_hits = await self._gather_direct_hits(question)

        if is_aggregate and not direct_hits:
            # For counting/listing all, fetch everything so LLM has full context.
            all_todos = await _fetch_all_todos(self._session)
            direct_hits = [ScoredTodo(todo=t, similarity=1.0) for t in all_todos]

        # 3. Semantic search (only if not already covered or to supplement).
        semantic_hits: list[ScoredTodo] = []
        if not is_aggregate or not direct_hits:
            query_vector = await self._embedder.embed(question)
            candidates = await self._embeddings.search(
                query_vector=query_vector, limit=self._settings.rag_top_k
            )
            semantic_hits = [
                c for c in candidates if c.similarity >= self._settings.rag_relevance_threshold
            ]

        # 4. Merge direct hits + semantic hits (deduplicated by id).
        relevant: list[ScoredTodo] = []
        seen_ids: set = set()

        # Direct hits take precedence (they have score 1.0 to signal exact match).
        for hit in direct_hits:
            if hit.todo.id not in seen_ids:
                relevant.append(hit)
                seen_ids.add(hit.todo.id)

        for hit in semantic_hits:
            if hit.todo.id not in seen_ids:
                relevant.append(hit)
                seen_ids.add(hit.todo.id)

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
        """Run direct DB queries based on the detected time/status/priority pattern."""
        scored: list[ScoredTodo] = []
        q = question  # shorthand

        # ── Status patterns ──────────────────────────────────────────────

        # Overdue: due_date < today and status != 'done'
        if re.search(
            r"\b(overdue|past\s*due|late|over\s*due|e?xpired|missed\s*deadline)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_overdue_todos(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Done / completed / finished
        if re.search(
            r"\b(done|completed?|finished?|closed|resolved)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_todos_by_status(self._session, TodoStatus.done)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # In-progress / pending / started
        if re.search(
            r"\b(in[\s-]?progress|pending|not\s*done|working\s*on|started|ongoing|active)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_todos_by_status(self._session, TodoStatus.in_progress)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Todo / not started / backlog / open
        if re.search(
            r"\b(not\s*started|to[\s-]?do|backlog|open\s*tasks?|new\s*tasks?|unstarted)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_todos_by_status(self._session, TodoStatus.todo)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # ── Due date patterns ────────────────────────────────────────────

        # Due today
        if re.search(r"\bdue\s*today\b|\btoday['\u2019]?s\s*(tasks?|todos?)\b", q, re.IGNORECASE):
            todos = await _fetch_due_today(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Due tomorrow
        if re.search(r"\bdue\s*tomorrow\b|\btomorrow['\u2019]?s\s*(tasks?|todos?)\b", q, re.IGNORECASE):
            todos = await _fetch_due_tomorrow(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Due this month
        if re.search(
            r"\b(this\s*month|due\s*this\s*month|monthly)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_due_this_month(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # "Due in next N days" — explicit day count
        match_days = re.search(
            r"\b(?:next|in(?:\s*the\s*next)?)\s+(\d+)\s*days?\b",
            q, re.IGNORECASE,
        )
        if match_days:
            days = int(match_days.group(1))
            todos = await _fetch_due_within_days(self._session, days)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # Upcoming / this week / due soon (default 7 days) — only if no explicit N-day match
        elif re.search(
            r"\b(upcoming|this\s*week|due\s*(this\s*week|soon|shortly))\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_due_within_days(self._session, 7)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # No due date
        if re.search(
            r"\b(no\s*due\s*date|without\s*due\s*date|no\s*deadline|without\s*deadline|undated)\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_no_due_date(self._session)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # ── Priority patterns ────────────────────────────────────────────

        if re.search(r"\b(high[\s-]?priority|urgent|critical|important)\b", q, re.IGNORECASE):
            todos = await _fetch_todos_by_priority(self._session, TodoPriority.high)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        if re.search(r"\b(medium[\s-]?priority|moderate|normal[\s-]?priority)\b", q, re.IGNORECASE):
            todos = await _fetch_todos_by_priority(self._session, TodoPriority.medium)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        if re.search(r"\b(low[\s-]?priority|minor|least\s*important)\b", q, re.IGNORECASE):
            todos = await _fetch_todos_by_priority(self._session, TodoPriority.low)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # ── Tag-based patterns ───────────────────────────────────────────

        # "tagged X", "with tag X", "tag X", "label X", "#X"
        tag_match = re.search(
            r"\b(?:tagged?|with\s+tag|label(?:led)?|under\s+tag)\s+[\"']?([a-zA-Z0-9_\-]+)[\"']?",
            q, re.IGNORECASE,
        )
        if not tag_match:
            # Try hashtag pattern: #tag
            tag_match = re.search(r"#([a-zA-Z0-9_\-]+)", q)
        if tag_match:
            tag = tag_match.group(1).lower()
            todos = await _fetch_todos_by_tag(self._session, tag)
            scored.extend(ScoredTodo(todo=t, similarity=1.0) for t in todos)

        # ── Aggregate / list-all patterns ────────────────────────────────
        # These are handled upstream in answer() via _is_aggregate_query(),
        # but we also trigger here for explicit "list all" / "show all" phrases.

        if re.search(
            r"\b(list|show|get|fetch|display)\s+(all|every)\b"
            r"|\ball\s+(tasks?|todos?|items?)\b"
            r"|\beverything\b",
            q, re.IGNORECASE,
        ):
            todos = await _fetch_all_todos(self._session)
            # Add only those not already present
            existing_ids = {s.todo.id for s in scored}
            scored.extend(
                ScoredTodo(todo=t, similarity=1.0)
                for t in todos
                if t.id not in existing_ids
            )

        return scored

    # ── prompt builder ───────────────────────────────────────────────────

    def _build_prompt(self, question: str, scored: list[ScoredTodo]) -> str:
        today = date.today()
        lines: list[str] = [
            f"Today's date: {today.isoformat()}\n",
            f"Total tasks in context: {len(scored)}\n",
            "Context — the user's relevant todos:\n",
        ]
        for i, c in enumerate(scored, start=1):
            t = c.todo
            lines.append(f"[{i}] {t.title}")
            if t.description:
                lines.append(f"    description: {t.description}")
            lines.append(f"    status: {t.status.value}, priority: {t.priority.value}")
            if t.due_date:
                overdue_flag = " (OVERDUE)" if t.due_date < today and t.status != TodoStatus.done else ""
                lines.append(f"    due: {t.due_date.isoformat()}{overdue_flag}")
            else:
                lines.append("    due: (no due date)")
            if t.tags:
                lines.append(f"    tags: {', '.join(t.tags)}")
            lines.append("")
        lines.append(f"Question: {question}")
        return "\n".join(lines)


# ── Intent helpers ────────────────────────────────────────────────────────


def _is_aggregate_query(question: str) -> bool:
    """Return True when the question is about counting or listing all tasks."""
    return bool(re.search(
        r"\b(how\s*many|total|count|all\s+tasks?|all\s+todos?|list\s+all|show\s+all"
        r"|every\s*(task|todo)|summarize|summary|overview|give\s+me\s+all)\b",
        question, re.IGNORECASE,
    ))

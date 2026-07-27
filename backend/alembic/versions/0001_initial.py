"""initial schema: todos + pgvector embeddings

Revision ID: 0001_initial
Revises:
Create Date: 2026-07-25

Creates the pgvector extension, the Phase 1 ``todos`` table, and the Phase 2
``todo_embeddings`` table (with a vector column and an HNSW index for fast
cosine similarity search).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.config import settings

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUS = ("todo", "in_progress", "done")
_PRIORITY = ("low", "medium", "high")


def upgrade() -> None:
    # Phase 2 needs pgvector; enabling it here means no manual DB step.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "todos",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="todo",
        ),
        sa.Column(
            "priority",
            sa.String(length=20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column(
            "tags",
            postgresql.ARRAY(sa.String()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('todo', 'in_progress', 'done')", name="ck_todos_status"
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')", name="ck_todos_priority"
        ),
    )
    op.create_index("ix_todos_status", "todos", ["status"])
    op.create_index("ix_todos_priority", "todos", ["priority"])
    op.create_index("ix_todos_due_date", "todos", ["due_date"])
    op.create_index("ix_todos_created_at", "todos", ["created_at"])

    op.create_table(
        "todo_embeddings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("todo_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(settings.embedding_dim), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["todo_id"], ["todos.id"], ondelete="CASCADE"
        ),
        sa.UniqueConstraint("todo_id", name="uq_todo_embeddings_todo_id"),
    )
    op.create_index(
        "ix_todo_embeddings_todo_id", "todo_embeddings", ["todo_id"]
    )
    # HNSW index for approximate nearest-neighbour cosine search.
    op.execute(
        "CREATE INDEX ix_todo_embeddings_vector "
        "ON todo_embeddings USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.drop_index("ix_todo_embeddings_vector", table_name="todo_embeddings")
    op.drop_index("ix_todo_embeddings_todo_id", table_name="todo_embeddings")
    op.drop_table("todo_embeddings")

    op.drop_index("ix_todos_created_at", table_name="todos")
    op.drop_index("ix_todos_due_date", table_name="todos")
    op.drop_index("ix_todos_priority", table_name="todos")
    op.drop_index("ix_todos_status", table_name="todos")
    op.drop_table("todos")

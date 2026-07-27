import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Pagination } from "@/components/todos/Pagination";
import { TodoFilters } from "@/components/todos/TodoFilters";
import { TodoItem } from "@/components/todos/TodoItem";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useToast } from "@/context/ToastContext";
import { useTodos } from "@/hooks/useTodos";
import type { TodoQuery, TodoUpdate } from "@/types/todo";
import { STATUS_LABELS } from "@/types/todo";

const DEFAULT_QUERY: TodoQuery = {
  sort: "created_at",
  order: "desc",
  page: 1,
  page_size: 10,
};

export function Dashboard() {
  const navigate = useNavigate();
  const [query, setQuery] = useState<TodoQuery>(DEFAULT_QUERY);
  const { todos, total, loading, error, edit, remove, stats } =
    useTodos(query);
  const { showToast } = useToast();

  // Delete confirmation state
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const patchQuery = (patch: Partial<TodoQuery>) =>
    setQuery((q) => ({ ...q, ...patch }));

  const handleEdit = async (id: string, payload: TodoUpdate) => {
    try {
      await edit(id, payload);
      showToast("Task updated successfully", "success");
    } catch {
      showToast("Failed to update task", "error");
    }
  };

  const handleDeleteRequest = async (id: string) => {
    setDeleteTarget(id);
  };

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await remove(deleteTarget);
      showToast("Task deleted successfully", "success");
    } catch {
      showToast("Failed to delete task", "error");
    } finally {
      setDeleting(false);
      setDeleteTarget(null);
    }
  };

  const handleDeleteCancel = () => {
    setDeleteTarget(null);
  };

  return (
    <div className="dashboard">
      {/* Stats Cards */}
      <div className="stats-grid">
        <div className="stat-card stat-card--total">
          <div className="stat-icon">📋</div>
          <div className="stat-info">
            <span className="stat-value">{stats.total}</span>
            <span className="stat-label">Total Tasks</span>
          </div>
        </div>
        <div className="stat-card stat-card--progress">
          <div className="stat-icon">🔄</div>
          <div className="stat-info">
            <span className="stat-value">{stats.inProgress}</span>
            <span className="stat-label">{STATUS_LABELS.in_progress}</span>
          </div>
        </div>
        <div className="stat-card stat-card--done">
          <div className="stat-icon">✅</div>
          <div className="stat-info">
            <span className="stat-value">{stats.done}</span>
            <span className="stat-label">{STATUS_LABELS.done}</span>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="action-bar">
        <button
          className="btn btn--primary btn--lg"
          onClick={() => navigate("/add")}
        >
          + Add New Task
        </button>
        <button
          className="btn btn--secondary btn--lg"
          onClick={() => navigate("/chat")}
        >
          💬 Chat with Tasks
        </button>
      </div>

      {/* Filters */}
      <TodoFilters query={query} onChange={patchQuery} total={total} />

      {/* Task List */}
      <div className="task-list-card card">
        <h2 className="card-title">All Tasks</h2>
        {loading && todos.length === 0 && (
          <div className="empty-state">
            <div className="spinner" />
            <p>Loading tasks…</p>
          </div>
        )}
        {error && <p className="form-error">{error}</p>}
        {!loading && !error && todos.length === 0 && (
          <div className="empty-state">
            <p className="empty-icon">📝</p>
            <p>No tasks yet.</p>
            <p className="muted">Click "+ Add New Task" to get started.</p>
          </div>
        )}
        {todos.length > 0 && (
          <ul className="todo-list">
            {todos.map((todo) => (
              <TodoItem
                key={todo.id}
                todo={todo}
                onEdit={handleEdit}
                onDelete={handleDeleteRequest}
              />
            ))}
          </ul>
        )}
        <Pagination
          page={query.page ?? 1}
          pageSize={query.page_size ?? 10}
          total={total}
          onPage={(page) => patchQuery({ page })}
        />
      </div>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Task"
        message="Are you sure you want to delete this task? This action cannot be undone."
        confirmLabel="Delete"
        cancelLabel="Cancel"
        onConfirm={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
        loading={deleting}
      />
    </div>
  );
}


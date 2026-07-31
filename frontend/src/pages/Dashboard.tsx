import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, ClipboardList, MessageCircle, Plus, TimerReset } from "lucide-react";

import { Pagination } from "@/components/todos/Pagination";
import { TodoFilters } from "@/components/todos/TodoFilters";
import { TodoItem } from "@/components/todos/TodoItem";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useToast } from "@/context/ToastContext";
import { useTodos } from "@/hooks/useTodos";
import type { TodoQuery, TodoUpdate } from "@/types/todo";
import { STATUS_LABELS } from "@/types/todo";

const DEFAULT_QUERY: TodoQuery = { sort: "created_at", order: "desc", page: 1, page_size: 10 };

export function Dashboard() {
  const navigate = useNavigate();
  const [query, setQuery] = useState<TodoQuery>(DEFAULT_QUERY);
  const { todos, total, loading, error, edit, remove, stats } = useTodos(query);
  const { showToast } = useToast();
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const patchQuery = (patch: Partial<TodoQuery>) => setQuery((q) => ({ ...q, ...patch }));
  const handleEdit = async (id: string, payload: TodoUpdate) => {
    try {
      await edit(id, payload);
      showToast("Task updated successfully", "success");
    } catch (error) {
      showToast(error instanceof Error ? error.message : "Failed to update task", "error");
      throw error;
    }
  };
  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try { await remove(deleteTarget); showToast("Task deleted successfully", "success"); }
    catch (error) { showToast(error instanceof Error ? error.message : "Failed to delete task", "error"); }
    finally { setDeleting(false); setDeleteTarget(null); }
  };

  return (
    <div className="dashboard">
      <section className="dashboard-hero">
        <div>
          <p className="eyebrow">YOUR WORKSPACE</p>
          <h2>Make room for what matters.</h2>
          <p className="hero-copy">Keep your tasks clear, organized, and moving forward.</p>
        </div>
        <button className="btn btn--primary btn--lg" onClick={() => navigate("/add")}>
          <Plus size={17} /> New task
        </button>
      </section>

      <section className="stats-grid" aria-label="Task summary">
        <div className="stat-card stat-card--total"><div className="stat-icon"><ClipboardList size={21} /></div><div className="stat-info"><span className="stat-value">{stats.total}</span><span className="stat-label">Total tasks</span></div></div>
        <div className="stat-card stat-card--progress"><div className="stat-icon"><TimerReset size={21} /></div><div className="stat-info"><span className="stat-value">{stats.inProgress}</span><span className="stat-label">{STATUS_LABELS.in_progress}</span></div></div>
        <div className="stat-card stat-card--done"><div className="stat-icon"><CheckCircle2 size={21} /></div><div className="stat-info"><span className="stat-value">{stats.done}</span><span className="stat-label">{STATUS_LABELS.done}</span></div></div>
      </section>

      <div className="action-bar"><button className="btn btn--secondary btn--lg action-link" onClick={() => navigate("/chat")}><MessageCircle size={18} /> Ask AI about your tasks</button></div>
      <TodoFilters query={query} onChange={patchQuery} total={total} />

      <section className="task-list-card card">
        <div className="section-heading"><div><p className="eyebrow">TASKS</p><h2 className="card-title">Your task list</h2></div></div>
        {loading && todos.length === 0 && <div className="empty-state"><div className="spinner" /><p>Loading tasks...</p></div>}
        {error && <p className="form-error">{error}</p>}
        {!loading && !error && todos.length === 0 && <div className="empty-state"><p className="empty-icon"><ClipboardList size={34} /></p><p>No tasks yet.</p><p className="muted">Create a task to start organizing your day.</p></div>}
        {todos.length > 0 && <ul className="todo-list">{todos.map((todo) => <TodoItem key={todo.id} todo={todo} onEdit={handleEdit} onDelete={async (id) => setDeleteTarget(id)} />)}</ul>}
        <Pagination page={query.page ?? 1} pageSize={query.page_size ?? 10} total={total} onPage={(page) => patchQuery({ page })} />
      </section>

      <ConfirmDialog open={deleteTarget !== null} title="Delete Task" message="Are you sure you want to delete this task? This action cannot be undone." confirmLabel="Delete" cancelLabel="Cancel" onConfirm={handleDeleteConfirm} onCancel={() => setDeleteTarget(null)} loading={deleting} />
    </div>
  );
}

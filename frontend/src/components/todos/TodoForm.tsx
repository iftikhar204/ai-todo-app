import { useState } from "react";
import type { FormEvent } from "react";

import type {
  TodoCreate,
  TodoPriority,
  TodoStatus,
} from "@/types/todo";
import { PRIORITY_LABELS, STATUS_LABELS } from "@/types/todo";

interface TodoFormProps {
  onSubmit: (payload: TodoCreate) => Promise<void>;
}

const EMPTY: TodoCreate = {
  title: "",
  description: "",
  due_date: "",
  status: "todo",
  priority: "medium",
  tags: [],
};

export function TodoForm({ onSubmit }: TodoFormProps) {
  const [form, setForm] = useState<TodoCreate>(EMPTY);
  const [tagsText, setTagsText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form.title.trim()) {
      setError("Title is required.");
      return;
    }
    if (!form.due_date) {
      setError("A due date is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        ...form,
        title: form.title.trim(),
        description: form.description?.trim() || null,
        due_date: form.due_date,
        tags: tagsText
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setForm(EMPTY);
      setTagsText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create todo");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="todo-form card" onSubmit={handleSubmit}>
      <div className="form-heading">
        <h2>Task details</h2>
        <p className="muted">Add the essentials now. You can always refine them later.</p>
      </div>

      <div className="field">
        <label htmlFor="title">Title</label>
        <input
          id="title"
          type="text"
          maxLength={200}
          placeholder="What needs doing?"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          required
        />
      </div>

      <div className="field">
        <label htmlFor="description">Description</label>
        <textarea
          id="description"
          rows={2}
          maxLength={5000}
          placeholder="Optional details"
          value={form.description ?? ""}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
        />
      </div>

      <div className="field-row">
        <div className="field">
          <label htmlFor="due">Due date <span aria-hidden="true">*</span></label>
          <input
            id="due"
            type="date"
            value={form.due_date}
            onChange={(e) => setForm({ ...form, due_date: e.target.value })}
            required
            aria-invalid={Boolean(error && !form.due_date)}
          />
        </div>

        <div className="field">
          <label htmlFor="status">Status</label>
          <select
            id="status"
            value={form.status}
            onChange={(e) =>
              setForm({ ...form, status: e.target.value as TodoStatus })
            }
          >
            {(Object.keys(STATUS_LABELS) as TodoStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="priority">Priority</label>
          <select
            id="priority"
            value={form.priority}
            onChange={(e) =>
              setForm({ ...form, priority: e.target.value as TodoPriority })
            }
          >
            {(Object.keys(PRIORITY_LABELS) as TodoPriority[]).map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABELS[p]}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="field">
        <label htmlFor="tags">Tags (comma separated)</label>
        <input
          id="tags"
          type="text"
          placeholder="work, urgent"
          maxLength={1019}
          value={tagsText}
          onChange={(e) => setTagsText(e.target.value)}
        />
      </div>

      {error && <p className="form-error">{error}</p>}

      <button type="submit" className="btn btn--primary" disabled={submitting}>
        {submitting ? "Adding…" : "Add todo"}
      </button>
    </form>
  );
}

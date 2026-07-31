import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { formatDate, isOverdue } from "@/lib/format";
import type { Todo, TodoStatus, TodoUpdate } from "@/types/todo";
import { PRIORITY_LABELS, STATUS_LABELS } from "@/types/todo";

interface TodoItemProps {
  todo: Todo;
  onEdit: (id: string, payload: TodoUpdate) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}

export function TodoItem({ todo, onEdit, onDelete }: TodoItemProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<TodoUpdate>({});
  const [error, setError] = useState<string | null>(null);

  const done = todo.status === "done";
  const overdue = isOverdue(todo.due_date, done);

  const startEdit = () => {
    setError(null);
    setDraft({
      title: todo.title,
      description: todo.description,
      due_date: todo.due_date ?? "",
      status: todo.status,
      priority: todo.priority,
      tags: todo.tags,
    });
    setEditing(true);
  };

  const save = async () => {
    if (!draft.title?.trim()) {
      setError("Title is required.");
      return;
    }
    if (!draft.due_date) {
      setError("A due date is required.");
      return;
    }
    try {
      await onEdit(todo.id, {
        ...draft,
        title: draft.title.trim(),
      });
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task.");
    }
  };

  const toggleDone = () =>
    onEdit(todo.id, { status: done ? "todo" : "done" });

  const cycleStatus = (status: TodoStatus) => onEdit(todo.id, { status });

  if (editing) {
    return (
      <li className="todo-item todo-item--editing card">
        <input
          className="edit-title"
          value={draft.title ?? ""}
          maxLength={200}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
        />
        <textarea
          rows={2}
          maxLength={5000}
          placeholder="Description"
          value={draft.description ?? ""}
          onChange={(e) =>
            setDraft({ ...draft, description: e.target.value })
          }
        />
        <div className="field-row">
          <input
            type="date"
            value={draft.due_date ?? ""}
            onChange={(e) => setDraft({ ...draft, due_date: e.target.value })}
            required
          />
          <select
            value={draft.priority}
            onChange={(e) =>
              setDraft({ ...draft, priority: e.target.value as Todo["priority"] })
            }
          >
            {Object.keys(PRIORITY_LABELS).map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABELS[p as Todo["priority"]]}
              </option>
            ))}
          </select>
          <select
            value={draft.status}
            onChange={(e) =>
              setDraft({ ...draft, status: e.target.value as TodoStatus })
            }
          >
            {Object.keys(STATUS_LABELS).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s as TodoStatus]}
              </option>
            ))}
          </select>
        </div>
        <div className="todo-actions">
          <button type="button" className="btn btn--primary" onClick={save}>
            Save
          </button>
          <button type="button" className="btn" onClick={() => setEditing(false)}>
            Cancel
          </button>
        </div>
        {error && <p className="form-error">{error}</p>}
      </li>
    );
  }

  return (
    <li className={`todo-item card ${done ? "todo-item--done" : ""}`}>
      <div className="todo-check">
        <input
          type="checkbox"
          checked={done}
          onChange={toggleDone}
          aria-label={done ? "Mark as not done" : "Mark as done"}
        />
      </div>

      <div className="todo-body">
        <div className="todo-title-row">
          <span className="todo-title">{todo.title}</span>
          <Badge variant={`priority-${todo.priority}`}>
            {PRIORITY_LABELS[todo.priority]}
          </Badge>
        </div>

        {todo.description && (
          <p className="todo-description">{todo.description}</p>
        )}

        <div className="todo-meta">
          <select
            className="status-select"
            value={todo.status}
            onChange={(e) => cycleStatus(e.target.value as TodoStatus)}
          >
            {Object.keys(STATUS_LABELS).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s as TodoStatus]}
              </option>
            ))}
          </select>

          {todo.due_date && (
            <Badge variant={overdue ? "overdue" : "due"}>
              {overdue ? "Overdue: " : "Due: "}
              {formatDate(todo.due_date)}
            </Badge>
          )}

          {todo.tags.map((tag) => (
            <Badge key={tag} variant="tag">
              #{tag}
            </Badge>
          ))}
        </div>
      </div>

      <div className="todo-actions">
        <button className="btn btn--ghost" onClick={startEdit}>
          Edit
        </button>
        <button
          className="btn btn--danger"
          onClick={() => onDelete(todo.id)}
        >
          Delete
        </button>
      </div>
    </li>
  );
}

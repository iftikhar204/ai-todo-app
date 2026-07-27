import { TodoItem } from "@/components/todos/TodoItem";
import type { Todo, TodoUpdate } from "@/types/todo";

interface TodoListProps {
  todos: Todo[];
  loading: boolean;
  error: string | null;
  onEdit: (id: string, payload: TodoUpdate) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}

export function TodoList({
  todos,
  loading,
  error,
  onEdit,
  onDelete,
}: TodoListProps) {
  if (loading && todos.length === 0) {
    return <p className="muted">Loading todos…</p>;
  }
  if (error) {
    return <p className="form-error">{error}</p>;
  }
  if (todos.length === 0) {
    return (
      <div className="empty card">
        <p>No todos yet.</p>
        <p className="muted">Create one to get started.</p>
      </div>
    );
  }

  return (
    <ul className="todo-list">
      {todos.map((todo) => (
        <TodoItem
          key={todo.id}
          todo={todo}
          onEdit={onEdit}
          onDelete={onDelete}
        />
      ))}
    </ul>
  );
}

import { useCallback, useEffect, useState } from "react";

import {
  createTodo,
  deleteTodo,
  listTodos,
  updateTodo,
} from "@/api/todos";
import type {
  Todo,
  TodoCreate,
  TodoQuery,
  TodoUpdate,
} from "@/types/todo";

interface TodoStats {
  total: number;
  inProgress: number;
  done: number;
  todo: number;
}

interface UseTodosResult {
  todos: Todo[];
  total: number;
  loading: boolean;
  error: string | null;
  stats: TodoStats;
  reload: () => Promise<void>;
  add: (payload: TodoCreate) => Promise<void>;
  edit: (id: string, payload: TodoUpdate) => Promise<void>;
  remove: (id: string) => Promise<void>;
}

/**
 * Owns the todo collection for the current query. Mutations optimistically
 * update the local list where safe, then reconcile with the server response.
 */
export function useTodos(query: TodoQuery): UseTodosResult {
  const [todos, setTodos] = useState<Todo[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const queryKey = JSON.stringify(query);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listTodos(query);
      setTodos(res.items);
      setTotal(res.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load todos");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queryKey]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const add = useCallback(
    async (payload: TodoCreate) => {
      await createTodo(payload);
      await reload();
    },
    [reload],
  );

  const edit = useCallback(
    async (id: string, payload: TodoUpdate) => {
      // Optimistic update for snappy UI.
      setTodos((prev) =>
        prev.map((t) => (t.id === id ? { ...t, ...payload } : t)),
      );
      try {
        const updated = await updateTodo(id, payload);
        setTodos((prev) => prev.map((t) => (t.id === id ? updated : t)));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Update failed");
        await reload();
        throw e;
      }
    },
    [reload],
  );

  const remove = useCallback(
    async (id: string) => {
      const snapshot = todos;
      setTodos((prev) => prev.filter((t) => t.id !== id));
      setTotal((n) => Math.max(0, n - 1));
      try {
        await deleteTodo(id);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Delete failed");
        setTodos(snapshot);
        setTotal((n) => n + 1);
        throw e;
      }
    },
    [todos],
  );

  const stats: TodoStats = {
    total,
    inProgress: todos.filter((t) => t.status === "in_progress").length,
    done: todos.filter((t) => t.status === "done").length,
    todo: todos.filter((t) => t.status === "todo").length,
  };

  return { todos, total, loading, error, stats, reload, add, edit, remove };
}

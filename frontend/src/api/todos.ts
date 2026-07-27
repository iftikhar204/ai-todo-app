import { request } from "@/api/client";
import type {
  Todo,
  TodoCreate,
  TodoListResponse,
  TodoQuery,
  TodoUpdate,
} from "@/types/todo";

export function listTodos(query: TodoQuery = {}): Promise<TodoListResponse> {
  return request<TodoListResponse>("/api/v1/todos", {
    query: {
      status: query.status,
      priority: query.priority,
      tag: query.tag,
      sort: query.sort,
      order: query.order,
      page: query.page,
      page_size: query.page_size,
    },
  });
}

export function getTodo(id: string): Promise<Todo> {
  return request<Todo>(`/api/v1/todos/${id}`);
}

export function createTodo(payload: TodoCreate): Promise<Todo> {
  return request<Todo>("/api/v1/todos", { method: "POST", body: payload });
}

export function updateTodo(id: string, payload: TodoUpdate): Promise<Todo> {
  return request<Todo>(`/api/v1/todos/${id}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deleteTodo(id: string): Promise<void> {
  return request<void>(`/api/v1/todos/${id}`, { method: "DELETE" });
}

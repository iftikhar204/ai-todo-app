export type TodoStatus = "todo" | "in_progress" | "done";
export type TodoPriority = "low" | "medium" | "high";

export interface Todo {
  id: string;
  title: string;
  description: string | null;
  due_date: string | null;
  status: TodoStatus;
  priority: TodoPriority;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface TodoCreate {
  title: string;
  description?: string | null;
  due_date: string;
  status?: TodoStatus;
  priority?: TodoPriority;
  tags?: string[];
}

export type TodoUpdate = Partial<TodoCreate>;

export interface TodoListResponse {
  items: Todo[];
  total: number;
  page: number;
  page_size: number;
}

export type SortField =
  | "created_at"
  | "updated_at"
  | "due_date"
  | "priority"
  | "status"
  | "title";
export type SortDir = "asc" | "desc";

export interface TodoQuery {
  status?: TodoStatus;
  priority?: TodoPriority;
  tag?: string;
  sort?: SortField;
  order?: SortDir;
  page?: number;
  page_size?: number;
}

export interface ChatSource {
  todo_id: string;
  title: string;
  similarity: number;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
}

export interface AgentAction {
  tool: string;
  arguments: Record<string, unknown>;
  status: "completed" | "failed";
  result: string;
}

export interface AgentFile {
  name: string;
  url: string;
}

export interface AgentResponse {
  answer: string;
  actions: AgentAction[];
  files: AgentFile[];
  confirmation_required: boolean;
  stopped_reason: string | null;
}

export const STATUS_LABELS: Record<TodoStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

export const PRIORITY_LABELS: Record<TodoPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
};

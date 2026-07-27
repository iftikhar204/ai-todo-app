import type {
  SortDir,
  SortField,
  TodoPriority,
  TodoQuery,
  TodoStatus,
} from "@/types/todo";
import { PRIORITY_LABELS, STATUS_LABELS } from "@/types/todo";

interface TodoFiltersProps {
  query: TodoQuery;
  onChange: (patch: Partial<TodoQuery>) => void;
  total: number;
}

export function TodoFilters({ query, onChange, total }: TodoFiltersProps) {
  return (
    <div className="filters card">
      <div className="filters-row">
        <label>
          Status
          <select
            value={query.status ?? ""}
            onChange={(e) =>
              onChange({
                status: (e.target.value || undefined) as TodoStatus | undefined,
                page: 1,
              })
            }
          >
            <option value="">All</option>
            {Object.keys(STATUS_LABELS).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s as TodoStatus]}
              </option>
            ))}
          </select>
        </label>

        <label>
          Priority
          <select
            value={query.priority ?? ""}
            onChange={(e) =>
              onChange({
                priority: (e.target.value || undefined) as
                  | TodoPriority
                  | undefined,
                page: 1,
              })
            }
          >
            <option value="">All</option>
            {Object.keys(PRIORITY_LABELS).map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABELS[p as TodoPriority]}
              </option>
            ))}
          </select>
        </label>

        <label>
          Sort by
          <select
            value={query.sort ?? "created_at"}
            onChange={(e) =>
              onChange({ sort: e.target.value as SortField })
            }
          >
            <option value="created_at">Created</option>
            <option value="due_date">Due date</option>
            <option value="priority">Priority</option>
            <option value="status">Status</option>
            <option value="title">Title</option>
          </select>
        </label>

        <label>
          Order
          <select
            value={query.order ?? "desc"}
            onChange={(e) => onChange({ order: e.target.value as SortDir })}
          >
            <option value="desc">Descending</option>
            <option value="asc">Ascending</option>
          </select>
        </label>
      </div>

      <p className="filters-count">{total} todo(s)</p>
    </div>
  );
}

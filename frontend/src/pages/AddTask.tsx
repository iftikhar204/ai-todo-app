import { useNavigate } from "react-router-dom";

import { TodoForm } from "@/components/todos/TodoForm";
import { useToast } from "@/context/ToastContext";
import { useTodos } from "@/hooks/useTodos";
import type { TodoCreate } from "@/types/todo";

export function AddTask() {
  const navigate = useNavigate();
  const { add } = useTodos({});
  const { showToast } = useToast();

  const handleSubmit = async (payload: TodoCreate) => {
    try {
      await add(payload);
      showToast("Task created successfully!", "success");
      navigate("/");
    } catch {
      showToast("Failed to create task", "error");
    }
  };

  return (
    <div className="page-add-task">
      <div className="page-header">
        <button className="btn btn--ghost" onClick={() => navigate("/")}>
          ← Back to Dashboard
        </button>
        <h1>Create New Task</h1>
      </div>
      <TodoForm onSubmit={handleSubmit} />
    </div>
  );
}


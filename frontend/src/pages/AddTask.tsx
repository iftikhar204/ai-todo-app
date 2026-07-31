import { ArrowLeft } from "lucide-react";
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
    } catch (error) {
      showToast(error instanceof Error ? error.message : "Failed to create task", "error");
      throw error;
    }
  };
  return <div className="page-add-task"><div className="page-header"><button className="btn btn--ghost" onClick={() => navigate("/")}><ArrowLeft size={16} /> Back to overview</button><div><p className="eyebrow">NEW TASK</p><h1>What needs your attention?</h1></div></div><TodoForm onSubmit={handleSubmit} /></div>;
}

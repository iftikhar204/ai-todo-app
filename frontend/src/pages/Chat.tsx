import { ArrowLeft } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { ChatPanel } from "@/components/chat/ChatPanel";

export function Chat() {
  const navigate = useNavigate();
  return <div className="page-chat"><div className="page-header"><button className="btn btn--ghost" onClick={() => navigate("/")}><ArrowLeft size={16} /> Back to overview</button><div><p className="eyebrow">AI ASSISTANT</p><h1>Ask about your work</h1></div></div><ChatPanel /></div>;
}

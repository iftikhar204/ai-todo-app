import { useNavigate } from "react-router-dom";

import { ChatPanel } from "@/components/chat/ChatPanel";

export function Chat() {
  const navigate = useNavigate();

  return (
    <div className="page-chat">
      <div className="page-header">
        <button className="btn btn--ghost" onClick={() => navigate("/")}>
          ← Back to Dashboard
        </button>
        <h1>Chat with Your Tasks</h1>
      </div>
      <ChatPanel />
    </div>
  );
}


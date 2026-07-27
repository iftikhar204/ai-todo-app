import { useState } from "react";
import type { FormEvent } from "react";

import { Badge } from "@/components/ui/Badge";
import { useChat } from "@/hooks/useChat";

const SUGGESTIONS = [
  "What is overdue?",
  "What's related to the client demo?",
  "Summarize my high-priority tasks",
];

export function ChatPanel() {
  const { turns, busy, ask } = useChat();
  const [question, setQuestion] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const q = question;
    setQuestion("");
    await ask(q);
  };

  return (
    <aside className="chat card">
      <div className="chat-header">
        <h2>Chat with your tasks</h2>
        <span className="muted">RAG · grounded in your todos</span>
      </div>

      <div className="chat-log">
        {turns.length === 0 && (
          <div className="chat-empty">
            <p className="muted">
              Ask a natural-language question about your todos. Answers cite the
              todos they were based on.
            </p>
            <div className="chat-suggestions">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  className="chip"
                  onClick={() => ask(s)}
                  disabled={busy}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((turn, i) => (
          <div key={i} className="chat-turn">
            <div className="chat-bubble chat-bubble--user">{turn.question}</div>

            {turn.pending && (
              <div className="chat-bubble chat-bubble--assistant chat-pending">
                Thinking…
              </div>
            )}

            {turn.error && (
              <div className="chat-bubble chat-bubble--error">{turn.error}</div>
            )}

            {turn.response && (
              <div className="chat-bubble chat-bubble--assistant">
                <p className="chat-answer">{turn.response.answer}</p>
                {turn.response.sources.length > 0 && (
                  <div className="chat-sources">
                    <span className="chat-sources-label">Sources</span>
                    {turn.response.sources.map((src) => (
                      <Badge
                        key={src.todo_id}
                        variant="source"
                        title={`similarity ${src.similarity.toFixed(3)}`}
                      >
                        {src.title}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      <form className="chat-input" onSubmit={submit}>
        <input
          type="text"
          placeholder="Ask about your todos…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
        />
        <button
          className="btn btn--primary"
          type="submit"
          disabled={busy || !question.trim()}
        >
          Ask
        </button>
      </form>
    </aside>
  );
}

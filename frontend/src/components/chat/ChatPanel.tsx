import { useState, useRef, useEffect } from "react";
import type { FormEvent } from "react";
import { Bot } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { useChat } from "@/hooks/useChat";

const SUGGESTIONS = [
  "How many tasks do I have?",
  "What is overdue?",
  "What's due today?",
];

function AnswerText({ text }: { text: string }) {
  const lines = text.split("\n");

  return (
    <>
      {lines.map((line, i) => (
        <span key={i}>
          {line}
          {i < lines.length - 1 && <br />}
        </span>
      ))}
    </>
  );
}

export function ChatPanel() {
  const { turns, busy, ask } = useChat();
  const [question, setQuestion] = useState("");
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [turns]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();

    const q = question.trim();
    if (!q) return;

    setQuestion("");
    await ask(q);
  };

  const handleSuggestion = async (s: string) => {
    await ask(s);
  };

  return (
    <aside className="chat card">
      <div className="chat-header">
        <h2>Chat with your tasks</h2>
        <span className="muted">
          RAG · grounded in your todos
        </span>
      </div>

      <div className="chat-log" ref={logRef}>
        {turns.length === 0 && (
          <div className="chat-empty">
            <p className="muted">
              Ask a natural-language question about your todos.
              Answers are grounded in your real task data.
            </p>

            <div className="chat-suggestions">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  className="chip"
                  onClick={() => handleSuggestion(s)}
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

            {/* User Message */}
            <div className="chat-bubble chat-bubble--user">
              {turn.question}
            </div>

            {/* Thinking */}
            {turn.pending && (
              <div className="assistant-message">
                <div className="assistant-avatar">
                  <Bot size={20} />
                </div>

                <div className="chat-bubble chat-bubble--assistant chat-pending">
                  Thinking...
                </div>
              </div>
            )}

            {/* Error */}
            {turn.error && (
              <div className="chat-bubble chat-bubble--error">
                {turn.error}
              </div>
            )}

            {/* Assistant Response */}
            {turn.response && (
              <div className="assistant-message">
                <div className="assistant-avatar">
                  <Bot size={20} />
                </div>

                <div className="chat-bubble chat-bubble--assistant">
                  <p className="chat-answer">
                    <AnswerText text={turn.response.answer} />
                  </p>

                  {turn.response.sources.length > 0 && (
                    <div className="chat-sources">
                      <span className="chat-sources-label">
                        Sources ({turn.response.sources.length})
                      </span>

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
              </div>
            )}
          </div>
        ))}
      </div>

      <form className="chat-input" onSubmit={submit}>
        <input
          type="text"
          placeholder="Ask about your todos..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
          maxLength={1000}
          required
          autoFocus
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

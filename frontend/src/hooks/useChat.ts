import { useCallback, useState } from "react";

import { askChat } from "@/api/chat";
import { ApiError } from "@/api/client";
import type { ChatResponse } from "@/types/todo";

export interface ChatTurn {
  question: string;
  response?: ChatResponse;
  error?: string;
  pending: boolean;
}

export function useChat() {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);

  const ask = useCallback(async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed) return;

    const index = turns.length;
    setTurns((prev) => [...prev, { question: trimmed, pending: true }]);
    setBusy(true);

    try {
      const response = await askChat(trimmed);
      setTurns((prev) =>
        prev.map((t, i) =>
          i === index ? { ...t, response, pending: false } : t,
        ),
      );
    } catch (e) {
      const message =
        e instanceof ApiError && e.status === 503
          ? "Chat is not configured — set GROQ_API_KEY on the backend to enable it."
          : e instanceof Error
            ? e.message
            : "Chat request failed";
      setTurns((prev) =>
        prev.map((t, i) =>
          i === index ? { ...t, error: message, pending: false } : t,
        ),
      );
    } finally {
      setBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [turns.length]);

  return { turns, busy, ask };
}

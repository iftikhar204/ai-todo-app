import { request } from "@/api/client";
import type { ChatResponse } from "@/types/todo";

export function askChat(question: string): Promise<ChatResponse> {
  return request<ChatResponse>("/api/v1/chat", {
    method: "POST",
    body: { question },
  });
}

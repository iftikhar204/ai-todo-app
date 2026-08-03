import { request } from "@/api/client";
import type { AgentResponse } from "@/types/todo";

export function runAgent(goal: string, confirmDestructive: boolean): Promise<AgentResponse> {
  return request<AgentResponse>("/api/v1/agents/run", {
    method: "POST",
    body: { goal, confirm_destructive: confirmDestructive },
  });
}

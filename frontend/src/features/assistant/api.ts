import { useMutation, useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import type { AssistantAnswer, AssistantStatus } from "./model.ts";

export function useAssistantStatus() {
  return useQuery({
    queryKey: ["assistant", "status"],
    queryFn: ({ signal }) => apiRequest<AssistantStatus>("/assistant/status", { signal }),
  });
}

/** POST /assistant/ask. A small local model on a CPU can take one to two minutes. */
export function useAsk() {
  return useMutation({
    mutationFn: (question: string) =>
      apiRequest<AssistantAnswer>("/assistant/ask", { method: "POST", body: { question } }),
  });
}

import { createFileRoute } from "@tanstack/react-router";

import { llmsFull, textResponse } from "@/docs/llms";

export const Route = createFileRoute("/llms-full.txt")({
  server: { handlers: { GET: () => textResponse(llmsFull()) } },
});

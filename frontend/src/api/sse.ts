import type { StreamEvent } from "../types/chat";

/**
 * Incrementally parse Server-Sent Event (SSE) frames from a text buffer.
 * Returns parsed events along with any incomplete trailing frame to keep.
 */
export function parseSseChunk(buffer: string): {
  events: StreamEvent[];
  remainder: string;
} {
  const normalized = buffer.replace(/\r\n/g, "\n");
  const blocks = normalized.split("\n\n");
  const remainder = blocks.pop() ?? "";
  const events: StreamEvent[] = [];

  for (const block of blocks) {
    if (!block.trim()) continue;

    let eventName = "";
    const dataLines: string[] = [];

    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice("event:".length).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice("data:".length).trim());
      }
    }

    if (!eventName || dataLines.length === 0) continue;

    const rawJson = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawJson) as Record<string, unknown>;
      if (eventName === "token" && typeof parsed.delta === "string") {
        events.push({ event: "token", data: { delta: parsed.delta } });
      } else if (
        eventName === "done" &&
        typeof parsed.conversation_id === "string" &&
        typeof parsed.content === "string"
      ) {
        events.push({
          event: "done",
          data: {
            conversation_id: parsed.conversation_id,
            content: parsed.content,
          },
        });
      } else if (
        eventName === "error" &&
        typeof parsed.code === "string" &&
        typeof parsed.message === "string"
      ) {
        events.push({
          event: "error",
          data: { code: parsed.code, message: parsed.message },
        });
      }
    } catch {
      events.push({
        event: "error",
        data: {
          code: "invalid_stream_event",
          message: "Received a malformed response event from the server.",
        },
      });
    }
  }

  return { events, remainder };
}

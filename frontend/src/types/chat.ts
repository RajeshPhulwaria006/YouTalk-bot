export type MessageRole = "user" | "assistant";

export interface ChatMessage {
  role: MessageRole;
  content: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface HealthResponse {
  status: string;
  checks: Record<string, string>;
}

export type StreamEvent =
  | { event: "token"; data: { delta: string } }
  | { event: "done"; data: { conversation_id: string; content: string } }
  | { event: "error"; data: { code: string; message: string } };

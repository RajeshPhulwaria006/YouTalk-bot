import type {
  AuthResponse,
  AuthUser,
  ConversationDetail,
  ConversationSummary,
  HealthResponse,
  StreamEvent,
} from "../types/chat";
import { parseSseChunk } from "./sse";

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").trim();
const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");
const TOKEN_STORAGE_KEY = "youtalk_access_token";

function apiUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

export function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browser contexts.
  }
}

function authHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
  } catch {
    // Ignore JSON parse failures on non-JSON error responses.
  }
  return `Request failed with status ${response.status}.`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }

  return (await response.json()) as T;
}

export function checkReadiness(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health/ready");
}

export async function registerAccount(
  email: string,
  displayName: string,
  password: string,
): Promise<AuthResponse> {
  const data = await requestJson<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, display_name: displayName, password }),
  });
  setAuthToken(data.access_token);
  return data;
}

export async function loginAccount(
  email: string,
  password: string,
): Promise<AuthResponse> {
  const data = await requestJson<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setAuthToken(data.access_token);
  return data;
}

export function fetchCurrentUser(): Promise<AuthUser> {
  return requestJson<AuthUser>("/api/v1/auth/me");
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const payload = await requestJson<{ items: ConversationSummary[] }>(
    "/api/v1/conversations",
  );
  return payload.items;
}

export function createConversation(title?: string): Promise<ConversationSummary> {
  return requestJson<ConversationSummary>("/api/v1/conversations", {
    method: "POST",
    body: JSON.stringify(title ? { title } : {}),
  });
}

export function getConversation(
  conversationId: string,
): Promise<ConversationDetail> {
  return requestJson<ConversationDetail>(
    `/api/v1/conversations/${encodeURIComponent(conversationId)}`,
  );
}

export function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  return requestJson<ConversationSummary>(
    `/api/v1/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ title }),
    },
  );
}

export async function deleteConversation(conversationId: string): Promise<void> {
  const response = await fetch(
    apiUrl(`/api/v1/conversations/${encodeURIComponent(conversationId)}`),
    { method: "DELETE", headers: authHeaders() },
  );
  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }
}

export async function streamChat(
  conversationId: string,
  message: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(apiUrl("/api/v1/chat/stream"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ conversation_id: conversationId, message }),
    signal,
  });

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }
  if (!response.body) {
    throw new ApiError("Streaming response body was empty.", 502);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const { events, remainder } = parseSseChunk(buffer);
      buffer = remainder;
      for (const event of events) {
        onEvent(event);
      }
    }

    buffer += decoder.decode();
    if (buffer.trim()) {
      const { events } = parseSseChunk(`${buffer}\n\n`);
      for (const event of events) {
        onEvent(event);
      }
    }
  } finally {
    reader.releaseLock();
  }
}

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Menu, PanelLeftOpen, RefreshCw, X } from "lucide-react";
import {
  checkReadiness,
  createConversation,
  deleteConversation,
  fetchCurrentUser,
  getAuthToken,
  getConversation,
  listConversations,
  renameConversation,
  setAuthToken,
  streamChat,
} from "./api/client";
import { AuthScreen } from "./components/AuthScreen";
import { ChatComposer } from "./components/ChatComposer";
import { EmptyState } from "./components/EmptyState";
import { MessageBubble } from "./components/MessageBubble";
import { Sidebar } from "./components/Sidebar";
import type { AuthUser, ChatMessage, ConversationSummary } from "./types/chat";
import type { PromptMode } from "./types/modes";

function deriveTitle(text: string): string {
  const cleaned = text.trim().replace(/\s+/g, " ");
  if (!cleaned) return "New conversation";
  return cleaned.length > 48 ? `${cleaned.slice(0, 48)}…` : cleaned;
}

export default function App() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecking, setAuthChecking] = useState(() => Boolean(getAuthToken()));

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [selectedMode, setSelectedMode] = useState<PromptMode | null>(null);
  const [composerFocusTick, setComposerFocusTick] = useState(0);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [backendReady, setBackendReady] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  const refreshConversations = useCallback(async () => {
    setLoadingList(true);
    try {
      const [readyResult, items] = await Promise.allSettled([
        checkReadiness(),
        listConversations(),
      ]);
      setBackendReady(readyResult.status === "fulfilled");
      if (items.status === "fulfilled") {
        setConversations(items.value);
        setError(null);
      } else {
        setError("Unable to reach the backend API. Make sure FastAPI is running.");
      }
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    fetchCurrentUser()
      .then((currentUser) => setUser(currentUser))
      .catch(() => {
        setAuthToken(null);
        setUser(null);
      })
      .finally(() => setAuthChecking(false));
  }, []);

  useEffect(() => {
    if (user) {
      void refreshConversations();
    }
  }, [user, refreshConversations]);

  const handleLogout = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setAuthToken(null);
    setUser(null);
    setConversations([]);
    setActiveId(null);
    setMessages([]);
    setDraft("");
    setSelectedMode(null);
    setError(null);
  };

  const handleNewChat = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setActiveId(null);
    setMessages([]);
    setDraft("");
    setSelectedMode(null);
    setError(null);
    setLastFailedPrompt(null);
  };

  const handleSelectMode = (mode: PromptMode) => {
    setSelectedMode((prev) => (prev?.id === mode.id ? null : mode));
    setComposerFocusTick((tick) => tick + 1);
  };

  const handleSelectConversation = async (id: string) => {
    if (id === activeId && !loadingMessages) return;
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setActiveId(id);
    setSelectedMode(null);
    setLoadingMessages(true);
    setError(null);
    setLastFailedPrompt(null);
    try {
      const detail = await getConversation(id);
      setMessages(detail.messages);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load conversation history.",
      );
      setMessages([]);
    } finally {
      setLoadingMessages(false);
    }
  };

  const handleRenameConversation = async (id: string, title: string) => {
    try {
      const updated = await renameConversation(id, title);
      setConversations((prev) =>
        prev.map((item) => (item.id === id ? updated : item)),
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to rename conversation.",
      );
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await deleteConversation(id);
      setConversations((prev) => prev.filter((item) => item.id !== id));
      if (activeId === id) {
        handleNewChat();
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete conversation.",
      );
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
  };

  const sendMessage = async (rawText: string, modeOverride?: PromptMode | null) => {
    const topicOrText = rawText.trim();
    if (!topicOrText || isStreaming) return;

    const activeMode = modeOverride !== undefined ? modeOverride : selectedMode;
    const content = activeMode ? activeMode.buildPrompt(topicOrText) : topicOrText;
    const titleSeed = activeMode
      ? `${activeMode.title.split(" ")[0]}: ${topicOrText}`
      : topicOrText;

    setError(null);
    setLastFailedPrompt(null);
    setDraft("");
    setSelectedMode(null);

    let targetId = activeId;
    if (!targetId) {
      try {
        const created = await createConversation(deriveTitle(titleSeed));
        targetId = created.id;
        setActiveId(created.id);
        setConversations((prev) => [created, ...prev]);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Unable to create conversation.",
        );
        setLastFailedPrompt(content);
        return;
      }
    }

    setMessages((prev) => [
      ...prev,
      { role: "user", content },
      { role: "assistant", content: "" },
    ]);
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat(
        targetId,
        content,
        (event) => {
          if (event.event === "token") {
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last && last.role === "assistant") {
                next[next.length - 1] = {
                  ...last,
                  content: last.content + event.data.delta,
                };
              }
              return next;
            });
          } else if (event.event === "done") {
            setMessages((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last && last.role === "assistant") {
                next[next.length - 1] = {
                  ...last,
                  content: event.data.content || last.content,
                };
              }
              return next;
            });
          } else if (event.event === "error") {
            setError(event.data.message);
            setLastFailedPrompt(content);
          }
        },
        controller.signal,
      );

      const updatedList = await listConversations();
      setConversations(updatedList);
      setBackendReady(true);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        // User intentionally cancelled streaming in the client.
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Connection interrupted while streaming response.",
        );
        setLastFailedPrompt(content);
      }
    } finally {
      abortRef.current = null;
      setIsStreaming(false);
    }
  };

  if (authChecking) {
    return (
      <div className="auth-shell">
        <div className="center-state">Loading session…</div>
      </div>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={(authedUser) => setUser(authedUser)} />;
  }

  return (
    <div className="app-shell">
      <div className="ambient-glow" aria-hidden="true" />
      <div className="ambient-orbit" aria-hidden="true" />

      <Sidebar
        user={user}
        conversations={conversations}
        activeId={activeId}
        loading={loadingList}
        isOpen={sidebarOpen}
        isCollapsed={sidebarCollapsed}
        theme={theme}
        onCloseMobile={() => setSidebarOpen(false)}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        onNewChat={handleNewChat}
        onSelect={(id) => void handleSelectConversation(id)}
        onRename={handleRenameConversation}
        onDelete={handleDeleteConversation}
        onToggleTheme={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
        onOpenAbout={() => setAboutOpen(true)}
        onLogout={handleLogout}
      />

      <main className="main-panel">
        <header className="top-bar">
          <button
            type="button"
            className="icon-btn mobile-only"
            aria-label="Open navigation menu"
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen(true)}
          >
            <Menu size={20} />
          </button>
          {sidebarCollapsed && (
            <button
              type="button"
              className="icon-btn desktop-only sidebar-reopen-btn"
              aria-label="Open sidebar"
              title="Open sidebar"
              aria-expanded={!sidebarCollapsed}
              onClick={() => setSidebarCollapsed(false)}
            >
              <PanelLeftOpen size={18} />
            </button>
          )}
          <span className="status-chip" role="status">
            <span
              className={`status-dot ${
                backendReady === true
                  ? "online"
                  : backendReady === false
                    ? "offline"
                    : "checking"
              }`}
            />
            <span>
              {backendReady === true
                ? "API Connected"
                : backendReady === false
                  ? "API Disconnected"
                  : "Connecting…"}
            </span>
          </span>
        </header>

        {error && (
          <div className="error-banner" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <span className="error-text">{error}</span>
            {lastFailedPrompt && (
              <button
                type="button"
                className="banner-action"
                onClick={() => void sendMessage(lastFailedPrompt, null)}
              >
                <RefreshCw size={13} />
                <span>Retry</span>
              </button>
            )}
            <button
              type="button"
              className="icon-btn"
              aria-label="Dismiss error"
              onClick={() => setError(null)}
            >
              <X size={14} />
            </button>
          </div>
        )}

        <div className="chat-scroll">
          {loadingMessages ? (
            <div className="center-state">Loading conversation…</div>
          ) : messages.length === 0 ? (
            <EmptyState
              selectedModeId={selectedMode?.id ?? null}
              onSelectMode={handleSelectMode}
            />
          ) : (
            <div className="message-list">
              {messages.map((message, index) => (
                <MessageBubble
                  key={`${index}-${message.role}`}
                  message={message}
                  isStreaming={
                    isStreaming &&
                    index === messages.length - 1 &&
                    message.role === "assistant"
                  }
                />
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        <div className="composer-dock">
          <ChatComposer
            value={draft}
            onChange={setDraft}
            onSubmit={() => void sendMessage(draft)}
            onStop={handleStop}
            selectedMode={selectedMode}
            onClearMode={() => setSelectedMode(null)}
            focusTrigger={composerFocusTick}
            isStreaming={isStreaming}
          />
        </div>
      </main>

      {aboutOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="about-title"
          onClick={() => setAboutOpen(false)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2 id="about-title">About YouTalk-bot</h2>
              <button
                type="button"
                className="icon-btn"
                aria-label="Close about dialog"
                onClick={() => setAboutOpen(false)}
              >
                <X size={16} />
              </button>
            </div>
            <p className="modal-body">
              A modular AI chat application powered by <strong>FastAPI</strong>,{" "}
              <strong>LangGraph</strong>, <strong>Groq</strong>, and{" "}
              <strong>React + TypeScript</strong>. Supports persistent conversation
              history and Server-Sent Event (SSE) streaming.
            </p>
            <p className="modal-note">
              Signed in as {user.email}. Each account only sees its own
              conversations.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

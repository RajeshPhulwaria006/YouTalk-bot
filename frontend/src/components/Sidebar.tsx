import { useEffect, useRef, useState } from "react";
import {
  Check,
  Info,
  LogOut,
  MessageSquare,
  Moon,
  PanelLeftClose,
  Pencil,
  Plus,
  Search,
  Sun,
  Trash2,
  X,
} from "lucide-react";
import type { AuthUser, ConversationSummary } from "../types/chat";
import { BrandMark } from "./BrandMark";

interface SidebarProps {
  user: AuthUser;
  conversations: ConversationSummary[];
  activeId: string | null;
  loading: boolean;
  isOpen: boolean;
  isCollapsed: boolean;
  theme: "dark" | "light";
  onCloseMobile: () => void;
  onToggleCollapse: () => void;
  onNewChat: () => void;
  onSelect: (id: string) => void;
  onRename: (id: string, title: string) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onToggleTheme: () => void;
  onOpenAbout: () => void;
  onLogout: () => void;
}

function formatRelativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const minutes = Math.floor(diffMs / 60_000);
  if (minutes < 1) return "now";
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d`;
  return new Date(iso).toLocaleDateString();
}

export function Sidebar({
  user,
  conversations,
  activeId,
  loading,
  isOpen,
  isCollapsed,
  theme,
  onCloseMobile,
  onToggleCollapse,
  onNewChat,
  onSelect,
  onRename,
  onDelete,
  onToggleTheme,
  onOpenAbout,
  onLogout,
}: SidebarProps) {
  const [query, setQuery] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const filtered = conversations.filter((item) =>
    item.title.toLowerCase().includes(query.trim().toLowerCase()),
  );

  const startEditing = (item: ConversationSummary) => {
    setEditingId(item.id);
    setDraftTitle(item.title);
  };

  const commitRename = async (id: string) => {
    const cleaned = draftTitle.trim();
    setEditingId(null);
    if (!cleaned) return;
    await onRename(id, cleaned);
  };

  return (
    <>
      {isOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close navigation menu"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`sidebar ${isOpen ? "open" : ""} ${isCollapsed ? "collapsed" : ""}`}
        aria-label="Conversations"
        aria-hidden={isCollapsed || undefined}
      >
        <div className="sidebar-header">
          <div className="brand-row">
            <BrandMark size={28} />
            <div className="brand-text">
              <span className="brand-title">YouTalk-bot</span>
              <span className="brand-subtitle">LangGraph</span>
            </div>
          </div>
          <button
            type="button"
            className="icon-btn desktop-only"
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            onClick={onToggleCollapse}
          >
            <PanelLeftClose size={18} />
          </button>
          <button
            type="button"
            className="icon-btn mobile-only"
            aria-label="Close sidebar"
            onClick={onCloseMobile}
          >
            <X size={18} />
          </button>
        </div>

        <button
          type="button"
          className="new-chat-btn"
          onClick={() => {
            onNewChat();
            onCloseMobile();
          }}
        >
          <Plus size={16} />
          <span>New Chat</span>
        </button>

        <div className="search-box">
          <Search size={15} className="search-icon" aria-hidden="true" />
          <input
            ref={searchRef}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search conversations..."
            aria-label="Search conversations"
          />
          <kbd className="kbd-hint" aria-hidden="true">
            Ctrl K
          </kbd>
        </div>

        <div className="sidebar-section-label">
          <span>Recent Chats</span>
          <span className="count-pill">{filtered.length}</span>
        </div>

        <div className="conversation-list" role="list">
          {loading ? (
            <div className="sidebar-empty">Loading conversations…</div>
          ) : filtered.length === 0 ? (
            <div className="sidebar-empty">
              {query.trim() ? "No matching chats." : "No conversations yet."}
            </div>
          ) : (
            filtered.map((item) => {
              const isActive = item.id === activeId;
              const isEditing = item.id === editingId;
              return (
                <div
                  key={item.id}
                  role="listitem"
                  className={`conversation-item ${isActive ? "active" : ""}`}
                >
                  {isEditing ? (
                    <div className="rename-row">
                      <input
                        autoFocus
                        value={draftTitle}
                        maxLength={120}
                        aria-label="Edit conversation title"
                        onChange={(e) => setDraftTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") void commitRename(item.id);
                          if (e.key === "Escape") setEditingId(null);
                        }}
                      />
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label="Save title"
                        onClick={() => void commitRename(item.id)}
                      >
                        <Check size={14} />
                      </button>
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label="Cancel rename"
                        onClick={() => setEditingId(null)}
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="conversation-select"
                        onClick={() => {
                          onSelect(item.id);
                          onCloseMobile();
                        }}
                      >
                        <MessageSquare size={15} className="conv-icon" aria-hidden="true" />
                        <span className="conv-copy">
                          <span className="conv-title">{item.title}</span>
                          <span className="conv-meta">
                            {formatRelativeTime(item.updated_at)}
                          </span>
                        </span>
                      </button>
                      <div className="conv-actions">
                        <button
                          type="button"
                          className="icon-btn"
                          aria-label={`Rename ${item.title}`}
                          onClick={() => startEditing(item)}
                        >
                          <Pencil size={13} />
                        </button>
                        <button
                          type="button"
                          className="icon-btn danger"
                          aria-label={`Delete ${item.title}`}
                          onClick={() => void onDelete(item.id)}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              );
            })
          )}
        </div>

        <div className="sidebar-footer">
          <div className="user-pill" title={user.email}>
            <span className="user-pill-info">
              <span className="user-pill-name">{user.display_name}</span>
              <span className="user-pill-email">{user.email}</span>
            </span>
            <button
              type="button"
              className="icon-btn"
              aria-label="Sign out"
              title="Sign out"
              onClick={onLogout}
            >
              <LogOut size={15} />
            </button>
          </div>
          <button type="button" className="footer-link" onClick={onOpenAbout}>
            <Info size={16} />
            <span>About</span>
          </button>
          <button type="button" className="footer-link" onClick={onToggleTheme}>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>
          </button>
        </div>
      </aside>
    </>
  );
}

import { useEffect, useRef, type FormEvent, type KeyboardEvent } from "react";
import { SendHorizontal, Square, X } from "lucide-react";
import type { PromptMode } from "../types/modes";

interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  selectedMode: PromptMode | null;
  onClearMode: () => void;
  focusTrigger?: number;
  isStreaming: boolean;
  disabled?: boolean;
  maxChars?: number;
}

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
  selectedMode,
  onClearMode,
  focusTrigger = 0,
  isStreaming,
  disabled = false,
  maxChars = 8000,
}: ChatComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [value]);

  useEffect(() => {
    if (focusTrigger > 0) {
      textareaRef.current?.focus();
    }
  }, [focusTrigger]);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!isStreaming && value.trim() && !disabled) {
      onSubmit();
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isStreaming && value.trim() && !disabled) {
        onSubmit();
      }
    }
  };

  const remaining = maxChars - value.length;
  const placeholder = selectedMode ? selectedMode.placeholder : "Ask anything…";
  const ModeIcon = selectedMode?.icon;

  return (
    <form className="composer" onSubmit={handleSubmit}>
      {selectedMode && ModeIcon && (
        <div className="mode-chip-row">
          <span className={`mode-chip ${selectedMode.accent}`}>
            <ModeIcon size={13} aria-hidden="true" />
            <span>{selectedMode.title}</span>
            <button
              type="button"
              className="mode-chip-clear"
              onClick={onClearMode}
              aria-label={`Remove ${selectedMode.title} mode`}
            >
              <X size={12} />
            </button>
          </span>
          <span className="mode-chip-hint">
            Enter your topic below — a tailored prompt will be added automatically.
          </span>
        </div>
      )}
      <div className={`composer-inner ${selectedMode ? `mode-${selectedMode.accent}` : ""}`}>
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          maxLength={maxChars}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          aria-label={selectedMode ? `${selectedMode.title} topic` : "Message input"}
        />
        {isStreaming ? (
          <button
            type="button"
            className="send-btn stop"
            onClick={onStop}
            aria-label="Stop generating"
          >
            <Square size={15} />
          </button>
        ) : (
          <button
            type="submit"
            className="send-btn"
            disabled={disabled || !value.trim()}
            aria-label="Send message"
          >
            <SendHorizontal size={17} />
          </button>
        )}
      </div>
      <div className="composer-hint">
        <span>Enter to send · Shift+Enter for new line</span>
        {remaining < 500 && (
          <span className={remaining < 100 ? "char-warn" : ""}>
            {remaining} left
          </span>
        )}
      </div>
    </form>
  );
}

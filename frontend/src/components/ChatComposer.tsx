import { useEffect, useRef, type FormEvent, type KeyboardEvent } from "react";
import { SendHorizontal, Square } from "lucide-react";

interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  isStreaming: boolean;
  disabled?: boolean;
  maxChars?: number;
}

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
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

  return (
    <form className="composer" onSubmit={handleSubmit}>
      <div className="composer-inner">
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          maxLength={maxChars}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask anything…"
          aria-label="Message input"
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

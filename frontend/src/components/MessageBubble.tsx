import { useState, type ComponentPropsWithoutRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, Copy, User } from "lucide-react";
import type { ChatMessage } from "../types/chat";
import { BrandMark } from "./BrandMark";

interface MessageBubbleProps {
  message: ChatMessage;
  isStreaming?: boolean;
}

function CodeBlock({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<"code">) {
  const [copied, setCopied] = useState(false);
  const match = /language-([\w-]+)/.exec(className ?? "");
  const codeText = String(children).replace(/\n$/, "");
  const isInline = !match && !codeText.includes("\n");

  if (isInline) {
    return (
      <code className="inline-code" {...props}>
        {children}
      </code>
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(codeText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard may be unavailable in restricted contexts.
    }
  };

  return (
    <div className="code-block">
      <div className="code-header">
        <span className="code-lang">{match?.[1] ?? "text"}</span>
        <button
          type="button"
          className="copy-btn"
          onClick={() => void handleCopy()}
          aria-label="Copy code"
        >
          {copied ? <Check size={13} /> : <Copy size={13} />}
          <span>{copied ? "Copied" : "Copy"}</span>
        </button>
      </div>
      <pre>
        <code className={className} {...props}>
          {codeText}
        </code>
      </pre>
    </div>
  );
}

export function MessageBubble({ message, isStreaming = false }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <article
      className={`message-row ${isUser ? "user" : "assistant"}`}
      aria-label={isUser ? "User message" : "Assistant message"}
    >
      <div className="message-avatar" aria-hidden="true">
        {isUser ? <User size={16} /> : <BrandMark size={20} />}
      </div>
      <div className="message-content">
        <div className="message-role">{isUser ? "You" : "YouTalk-bot"}</div>
        {isUser ? (
          <p className="user-text">{message.content}</p>
        ) : (
          <div className="markdown-body">
            {message.content ? (
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{ code: CodeBlock }}
              >
                {message.content}
              </ReactMarkdown>
            ) : isStreaming ? (
              <span className="typing-dots" aria-label="Generating response">
                <span />
                <span />
                <span />
              </span>
            ) : (
              <span className="empty-reply">(No content returned)</span>
            )}
            {isStreaming && message.content && (
              <span className="stream-cursor" aria-hidden="true" />
            )}
          </div>
        )}
      </div>
    </article>
  );
}

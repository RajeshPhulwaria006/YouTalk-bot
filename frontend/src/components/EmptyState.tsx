import { Check, ChevronRight } from "lucide-react";
import { PROMPT_MODES, type PromptMode } from "../types/modes";
import { BrandMark } from "./BrandMark";

interface EmptyStateProps {
  selectedModeId: PromptMode["id"] | null;
  onSelectMode: (mode: PromptMode) => void;
}

export function EmptyState({ selectedModeId, onSelectMode }: EmptyStateProps) {
  return (
    <section className="empty-state" aria-label="Welcome">
      <div className="hero-badge">
        <BrandMark size={48} />
      </div>
      <h1 className="hero-title">
        Welcome to <span className="accent-orange">YouTalk-bot</span>
      </h1>
      <p className="hero-subtitle">
        Pick a mode below and enter your topic, or start chatting freely.
      </p>

      <div className="starter-grid">
        {PROMPT_MODES.map((mode) => {
          const Icon = mode.icon;
          const isSelected = mode.id === selectedModeId;
          return (
            <button
              key={mode.id}
              type="button"
              aria-pressed={isSelected}
              className={`starter-card ${mode.accent} ${isSelected ? "selected" : ""}`}
              onClick={() => onSelectMode(mode)}
            >
              <span className={`starter-icon ${mode.accent}`} aria-hidden="true">
                <Icon size={20} />
              </span>
              <span className="starter-copy">
                <span className="starter-title">{mode.title}</span>
                <span className="starter-subtitle">{mode.subtitle}</span>
              </span>
              {isSelected ? (
                <Check size={16} className={`starter-chevron selected-${mode.accent}`} aria-hidden="true" />
              ) : (
                <ChevronRight size={16} className="starter-chevron" aria-hidden="true" />
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}

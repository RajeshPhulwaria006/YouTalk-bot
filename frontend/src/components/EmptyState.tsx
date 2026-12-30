import { ChevronRight, Code2, FlaskConical, LineChart, Rocket } from "lucide-react";
import { BrandMark } from "./BrandMark";

interface StarterPrompt {
  title: string;
  subtitle: string;
  prompt: string;
  accent: "orange" | "green";
  icon: typeof Code2;
}

const STARTERS: StarterPrompt[] = [
  {
    title: "Explain a concept",
    subtitle: "Break down a topic step by step",
    prompt: "Explain how LangGraph manages conversation state and checkpoints step by step.",
    accent: "orange",
    icon: Code2,
  },
  {
    title: "Analyze a problem",
    subtitle: "Compare trade-offs and options",
    prompt: "Compare SQLite vs PostgreSQL for a multi-user AI chat backend.",
    accent: "green",
    icon: LineChart,
  },
  {
    title: "Explore ideas",
    subtitle: "Brainstorm practical approaches",
    prompt: "Suggest 5 useful read-only tools I could add to a LangGraph chatbot.",
    accent: "green",
    icon: FlaskConical,
  },
  {
    title: "Plan a build",
    subtitle: "Turn a goal into concrete steps",
    prompt: "Outline a checklist to harden a FastAPI + React streaming chat app.",
    accent: "orange",
    icon: Rocket,
  },
];

interface EmptyStateProps {
  onPickPrompt: (prompt: string) => void;
}

export function EmptyState({ onPickPrompt }: EmptyStateProps) {
  return (
    <section className="empty-state" aria-label="Welcome">
      <div className="hero-badge">
        <BrandMark size={48} />
      </div>
      <h1 className="hero-title">
        Welcome to <span className="accent-orange">YouTalk-bot</span>
      </h1>
      <p className="hero-subtitle">
        Your stateful AI assistant powered by LangGraph and Groq.
      </p>

      <div className="starter-grid">
        {STARTERS.map((starter) => {
          const Icon = starter.icon;
          return (
            <button
              key={starter.title}
              type="button"
              className={`starter-card ${starter.accent}`}
              onClick={() => onPickPrompt(starter.prompt)}
            >
              <span className={`starter-icon ${starter.accent}`} aria-hidden="true">
                <Icon size={20} />
              </span>
              <span className="starter-copy">
                <span className="starter-title">{starter.title}</span>
                <span className="starter-subtitle">{starter.subtitle}</span>
              </span>
              <ChevronRight size={16} className="starter-chevron" aria-hidden="true" />
            </button>
          );
        })}
      </div>
    </section>
  );
}

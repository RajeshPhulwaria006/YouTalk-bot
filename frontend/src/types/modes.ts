import { Code2, FlaskConical, LineChart, Rocket } from "lucide-react";

export type PromptModeId = "explain" | "analyze" | "explore" | "plan";

export interface PromptMode {
  id: PromptModeId;
  title: string;
  subtitle: string;
  accent: "orange" | "green";
  icon: typeof Code2;
  placeholder: string;
  buildPrompt: (topic: string) => string;
}

export const PROMPT_MODES: PromptMode[] = [
  {
    id: "explain",
    title: "Explain a concept",
    subtitle: "Break down a topic step by step",
    accent: "orange",
    icon: Code2,
    placeholder: "Enter a concept to explain (e.g., LangGraph checkpoints, transformers)…",
    buildPrompt: (topic) =>
      `Explain the concept of "${topic}" clearly and step by step. Start with a brief intuitive overview, cover the key mechanics with a simple example, mention common misconceptions, and finish with a short summary.`,
  },
  {
    id: "analyze",
    title: "Analyze a problem",
    subtitle: "Compare trade-offs and options",
    accent: "green",
    icon: LineChart,
    placeholder: "Describe the problem or decision to analyze…",
    buildPrompt: (topic) =>
      `Analyze the following problem: "${topic}". Break down the root factors, compare the main approaches with pros and cons, highlight risks or edge cases, and recommend a practical path forward.`,
  },
  {
    id: "explore",
    title: "Explore ideas",
    subtitle: "Brainstorm practical approaches",
    accent: "green",
    icon: FlaskConical,
    placeholder: "Enter a topic or goal to brainstorm ideas for…",
    buildPrompt: (topic) =>
      `Brainstorm 5–7 creative yet practical ideas around "${topic}". For each idea, briefly describe how it works, why it is valuable, and the best first step to test it.`,
  },
  {
    id: "plan",
    title: "Plan a build",
    subtitle: "Turn a goal into concrete steps",
    accent: "orange",
    icon: Rocket,
    placeholder: "Enter what you want to build (e.g., RAG doc assistant, CLI tool)…",
    buildPrompt: (topic) =>
      `Create a practical, phased implementation plan to build "${topic}". Include architecture highlights, core milestones, key risks, testing checks, and a clear MVP scope to start with.`,
  },
];

import { FileText, Sparkles } from "lucide-react";

export function UpcomingModulePage({
  title,
  description,
  icon,
}: {
  title: string;
  description: string;
  icon: "assistant" | "reports";
}) {
  const Icon = icon === "assistant" ? Sparkles : FileText;
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 py-20 text-center">
      <div className="border-2 border-ink bg-sci p-4 text-white shadow-brutal-sm">
        <Icon className="h-8 w-8" />
      </div>
      <span className="swiss-index">[MODULE 05 // PENDING]</span>
      <h1 className="font-display text-xl font-bold uppercase text-ink dark:text-paper">{title}</h1>
      <p className="max-w-md font-mono text-xs leading-relaxed text-ink-muted dark:text-slate-400">
        {description}
      </p>
    </div>
  );
}

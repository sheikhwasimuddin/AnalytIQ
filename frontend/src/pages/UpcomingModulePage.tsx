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
      <div className="rounded-2xl bg-brand-50 p-4 dark:bg-brand-500/15">
        <Icon className="h-8 w-8 text-brand-600 dark:text-brand-400" />
      </div>
      <h1 className="text-xl font-bold text-slate-900 dark:text-white">{title}</h1>
      <p className="max-w-md text-sm text-slate-500 dark:text-slate-400">{description}</p>
      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
        Scheduled for Module 5
      </span>
    </div>
  );
}

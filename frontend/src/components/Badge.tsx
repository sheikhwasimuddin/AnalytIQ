import { cn } from "../lib/format";

interface BadgeProps {
  children: React.ReactNode;
  variant?: "brand" | "success" | "warning" | "danger" | "neutral" | "demo";
  className?: string;
}

const STYLES: Record<NonNullable<BadgeProps["variant"]>, string> = {
  brand: "border-ink bg-sci text-white dark:border-sci-dark dark:bg-sci-dark dark:text-white",
  success: "border-ink bg-emerald-400 text-ink dark:border-emerald-400 dark:bg-emerald-500/20 dark:text-emerald-300",
  warning: "border-ink bg-amber-300 text-ink dark:border-amber-400 dark:bg-amber-500/20 dark:text-amber-300",
  danger: "border-ink bg-rose-500 text-white dark:border-rose-400 dark:bg-rose-500/20 dark:text-rose-300",
  neutral: "border-ink bg-paper-dim text-ink dark:border-slate-600 dark:bg-ink-800 dark:text-slate-200",
  demo: "border-ink bg-ink text-white dark:border-white dark:bg-paper dark:text-ink",
};

export function Badge({ children, variant = "neutral", className }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-none border px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider",
        STYLES[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

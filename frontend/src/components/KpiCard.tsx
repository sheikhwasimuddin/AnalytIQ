import { ArrowDownRight, ArrowUpRight, Minus, type LucideIcon } from "lucide-react";
import { cn, formatPct } from "../lib/format";

interface KpiCardProps {
  title: string;
  value: string;
  subtitle?: string;
  changePct?: number | null;
  icon: LucideIcon;
  accent?: "brand" | "emerald" | "amber" | "sky" | "rose" | "purple";
}

const ACCENTS = {
  brand: "border-ink bg-sci text-white dark:border-white/70 dark:bg-sci-dark",
  emerald: "border-ink bg-emerald-400 text-ink dark:border-emerald-400 dark:bg-emerald-500/20 dark:text-emerald-300",
  amber: "border-ink bg-amber-300 text-ink dark:border-amber-400 dark:bg-amber-500/20 dark:text-amber-300",
  sky: "border-ink bg-sky-300 text-ink dark:border-sky-400 dark:bg-sky-500/20 dark:text-sky-300",
  rose: "border-ink bg-rose-500 text-white dark:border-rose-400 dark:bg-rose-500/20 dark:text-rose-300",
  purple: "border-ink bg-ink text-white dark:border-white dark:bg-paper dark:text-ink",
};

export function KpiCard({
  title,
  value,
  subtitle,
  changePct,
  icon: Icon,
  accent = "brand",
}: KpiCardProps) {
  const hasDelta = changePct !== undefined && changePct !== null;
  const isPositive = (changePct ?? 0) > 0;
  const isNegative = (changePct ?? 0) < 0;

  return (
    <div className="surface-card-interactive group flex flex-col justify-between p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-ink-muted dark:text-slate-400">
          {title}
        </p>
        <div className={cn("shrink-0 border-2 p-1.5 transition-transform group-hover:rotate-3", ACCENTS[accent])}>
          <Icon className="h-3.5 w-3.5" />
        </div>
      </div>

      <p className="tabular mt-3 truncate font-display text-2xl font-bold tracking-tight text-ink dark:text-paper">
        {value}
      </p>

      {(hasDelta || subtitle) && (
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-hairline pt-2.5 dark:border-slate-800">
          {hasDelta && (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 border border-ink px-1.5 py-0.5 font-mono text-[10px] font-bold",
                isPositive && "bg-emerald-300 text-ink dark:border-emerald-400 dark:bg-emerald-500/20 dark:text-emerald-300",
                isNegative && "bg-rose-500 text-white dark:border-rose-400 dark:bg-rose-500/20 dark:text-rose-300",
                !isPositive && !isNegative && "bg-paper-dim text-ink dark:border-slate-600 dark:bg-ink-800 dark:text-slate-300"
              )}
            >
              {isPositive ? (
                <ArrowUpRight className="h-3 w-3" />
              ) : isNegative ? (
                <ArrowDownRight className="h-3 w-3" />
              ) : (
                <Minus className="h-3 w-3" />
              )}
              {formatPct(Math.abs(changePct!), 1)}
            </span>
          )}
          {subtitle && (
            <span className="font-mono text-[10px] uppercase tracking-wider text-ink-muted dark:text-slate-400">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

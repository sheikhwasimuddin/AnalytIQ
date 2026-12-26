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
  brand: "bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-400",
  emerald: "bg-emerald-50 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-400",
  amber: "bg-amber-50 text-amber-600 dark:bg-amber-500/15 dark:text-amber-400",
  sky: "bg-sky-50 text-sky-600 dark:bg-sky-500/15 dark:text-sky-400",
  rose: "bg-rose-50 text-rose-600 dark:bg-rose-500/15 dark:text-rose-400",
  purple: "bg-purple-50 text-purple-600 dark:bg-purple-500/15 dark:text-purple-400",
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
    <div className="surface-card group p-5 hover:border-brand-300/70 dark:hover:border-brand-700/70">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-2">
          <p className="truncate text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {title}
          </p>
          <p className="truncate text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {value}
          </p>
        </div>
        <div className={cn("shrink-0 rounded-xl p-2.5 transition-transform group-hover:scale-105", ACCENTS[accent])}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
      {(hasDelta || subtitle) && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {hasDelta && (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-xs font-semibold",
                isPositive && "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
                isNegative && "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-400",
                !isPositive && !isNegative && "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
              )}
            >
              {isPositive ? (
                <ArrowUpRight className="h-3.5 w-3.5" />
              ) : isNegative ? (
                <ArrowDownRight className="h-3.5 w-3.5" />
              ) : (
                <Minus className="h-3.5 w-3.5" />
              )}
              {formatPct(Math.abs(changePct!), 1)}
            </span>
          )}
          {subtitle && (
            <span className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</span>
          )}
        </div>
      )}
    </div>
  );
}

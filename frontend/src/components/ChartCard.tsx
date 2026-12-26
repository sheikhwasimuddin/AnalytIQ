import { cn } from "../lib/format";

interface ChartCardProps {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  figure?: string;
}

export function ChartCard({ title, subtitle, action, children, className, figure }: ChartCardProps) {
  return (
    <div className={cn("surface-card flex flex-col", className)}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b-2 border-ink bg-paper px-5 py-3.5 dark:border-slate-700 dark:bg-ink-800/70">
        <div>
          <div className="flex items-center gap-2">
            {figure && <span className="swiss-index">[{figure}]</span>}
            <h3 className="font-display text-sm font-bold uppercase tracking-tight text-ink dark:text-paper">
              {title}
            </h3>
          </div>
          {subtitle && (
            <p className="mt-0.5 font-mono text-[11px] text-ink-muted dark:text-slate-400">
              {subtitle}
            </p>
          )}
        </div>
        {action && <div className="flex items-center gap-2">{action}</div>}
      </div>
      <div className="min-h-0 flex-1 p-5">{children}</div>
    </div>
  );
}

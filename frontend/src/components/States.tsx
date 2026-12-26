import { AlertCircle, Database, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";

export function LoadingState({ label = "COMPUTING QUERY ON POSTGRESQL..." }: { label?: string }) {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 py-16 text-center">
      <Loader2 className="h-7 w-7 animate-spin text-sci dark:text-sci-dark" />
      <p className="font-mono text-xs font-bold uppercase tracking-widest text-ink-muted dark:text-slate-400">
        {label}
      </p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 border-rose-500 bg-rose-50 py-10 text-center dark:bg-rose-500/10">
      <div className="border-2 border-ink bg-rose-500 p-2 text-white">
        <AlertCircle className="h-5 w-5" />
      </div>
      <div className="max-w-md space-y-1">
        <h3 className="font-display text-sm font-bold uppercase text-ink dark:text-paper">
          Query / Request Error
        </h3>
        <p className="font-mono text-xs text-rose-700 dark:text-rose-300">{message}</p>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="btn-secondary mt-1 py-1.5 text-[10px]">
          Retry Request
        </button>
      )}
    </div>
  );
}

export function EmptyDatasetState() {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-4 py-16 text-center">
      <div className="border-2 border-ink bg-sci p-3 text-white shadow-brutal-sm">
        <Database className="h-7 w-7" />
      </div>
      <div className="max-w-md space-y-1">
        <span className="swiss-index">[EMPTY STATE]</span>
        <h3 className="font-display text-lg font-bold uppercase text-ink dark:text-paper">
          No Active Dataset
        </h3>
        <p className="text-sm text-ink-muted dark:text-slate-400">
          Upload a CSV/Excel dataset or generate the synthetic retail demo dataset to activate
          analytics and ML models.
        </p>
      </div>
      <Link to="/app/etl" className="btn-primary">
        Open Data &amp; ETL Pipeline
      </Link>
    </div>
  );
}

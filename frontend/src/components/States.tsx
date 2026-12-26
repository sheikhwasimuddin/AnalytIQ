import { AlertCircle, Database, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";

export function LoadingState({ label = "Loading analytics from PostgreSQL..." }: { label?: string }) {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 py-16 text-center">
      <Loader2 className="h-8 w-8 animate-spin text-brand-500" />
      <p className="text-sm font-medium text-slate-600 dark:text-slate-400">{label}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 border-rose-200 py-12 text-center dark:border-rose-900/50">
      <div className="rounded-full bg-rose-50 p-3 dark:bg-rose-500/10">
        <AlertCircle className="h-6 w-6 text-rose-600 dark:text-rose-400" />
      </div>
      <div className="max-w-md space-y-1">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          Unable to load data
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400">{message}</p>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="btn-secondary mt-1 py-2 text-xs">
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyDatasetState() {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-4 py-16 text-center">
      <div className="rounded-2xl bg-brand-50 p-4 dark:bg-brand-500/10">
        <Database className="h-8 w-8 text-brand-600 dark:text-brand-400" />
      </div>
      <div className="max-w-md space-y-1">
        <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
          No dataset selected
        </h3>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload a CSV/Excel dataset or generate the synthetic retail demo dataset to unlock all
          dashboards and ML models.
        </p>
      </div>
      <Link to="/etl" className="btn-primary">
        Go to Data Upload &amp; ETL
      </Link>
    </div>
  );
}

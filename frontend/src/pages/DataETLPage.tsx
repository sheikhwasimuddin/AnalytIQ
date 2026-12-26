import { CheckCircle2, Database, FileSpreadsheet, Loader2, Sparkles, Trash2, UploadCloud } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "../components/Badge";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { formatDate } from "../lib/format";
import type { ETLJob, PaginatedResponse } from "../types/api";

export function DataETLPage() {
  const { datasets, refreshDatasets, setActiveDatasetId } = useDataset();
  const [jobs, setJobs] = useState<ETLJob[]>([]);
  const [selectedJob, setSelectedJob] = useState<ETLJob | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [datasetName, setDatasetName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [message, setMessage] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadJobs = useCallback(async () => {
    const res = await api.get<PaginatedResponse<ETLJob>>("/etl/jobs?page_size=25");
    setJobs(res.data.items);
  }, []);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const inspectJob = async (jobId: string) => {
    const res = await api.get<ETLJob>(`/etl/jobs/${jobId}`);
    setSelectedJob(res.data);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setMessage(null);
    try {
      const form = new FormData();
      form.append("file", file);
      if (datasetName.trim()) form.append("dataset_name", datasetName.trim());
      const res = await api.post("/etl/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setFile(null);
      setDatasetName("");
      await refreshDatasets(res.data.dataset.id);
      await loadJobs();
      await inspectJob(res.data.etl_job.id);
      setMessage({
        type: "ok",
        text: `Loaded ${res.data.etl_job.rows_loaded.toLocaleString()} rows into PostgreSQL (${res.data.etl_job.status}).`,
      });
    } catch (err) {
      setMessage({ type: "err", text: extractApiError(err) });
    } finally {
      setUploading(false);
    }
  };

  const handleSeedDemo = async () => {
    setSeeding(true);
    setMessage(null);
    try {
      const res = await api.post("/etl/seed-demo", {});
      await refreshDatasets(res.data.dataset.id);
      await loadJobs();
      await inspectJob(res.data.etl_job.id);
      setMessage({
        type: "ok",
        text: `Generated synthetic demo dataset (${res.data.etl_job.rows_loaded.toLocaleString()} line items).`,
      });
    } catch (err) {
      setMessage({ type: "err", text: extractApiError(err) });
    } finally {
      setSeeding(false);
    }
  };

  const handleDeleteDataset = async (id: string) => {
    if (!confirm("Delete this dataset and all associated records from PostgreSQL?")) return;
    await api.delete(`/datasets/${id}`);
    await refreshDatasets();
    await loadJobs();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Data Upload &amp; ETL Pipeline
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Supports Generic Retail, Olist, and Rossmann CSV/Excel files with automated validation &amp; audit logs
          </p>
        </div>
        <button onClick={handleSeedDemo} disabled={seeding} className="btn-secondary text-xs">
          {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4 text-purple-500" />}
          Generate Demo Dataset
        </button>
      </div>

      {message && (
        <div
          className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
            message.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900/50 dark:bg-emerald-500/10 dark:text-emerald-300"
              : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-900/50 dark:bg-rose-500/10 dark:text-rose-300"
          }`}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {message.text}
        </div>
      )}

      {/* Upload form */}
      <form onSubmit={handleUpload} className="surface-card p-6">
        <div className="grid gap-5 lg:grid-cols-3">
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-6 text-center transition hover:border-brand-400 hover:bg-brand-50/30 lg:col-span-2 dark:border-slate-700 dark:bg-slate-800/40">
            <UploadCloud className="mb-2 h-8 w-8 text-brand-500" />
            <span className="text-sm font-semibold text-slate-900 dark:text-white">
              {file ? file.name : "Click to select a CSV or Excel file (.csv, .xlsx, .xls)"}
            </span>
            <span className="mt-1 text-xs text-slate-500">
              Extract → Validate → Deduplicate → Impute → Load into PostgreSQL
            </span>
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </label>

          <div className="flex flex-col justify-between gap-3">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Dataset Name (optional)
              </label>
              <input
                type="text"
                value={datasetName}
                onChange={(e) => setDatasetName(e.target.value)}
                placeholder="e.g. Olist 2018 Orders"
                className="input-field"
              />
            </div>
            <button type="submit" disabled={!file || uploading} className="btn-primary w-full py-3">
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />}
              Run ETL Pipeline
            </button>
          </div>
        </div>
      </form>

      {/* Registered datasets */}
      <div className="surface-card overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Datasets in PostgreSQL ({datasets.length})
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Type</th>
                <th className="px-5 py-3">Origin</th>
                <th className="px-5 py-3 text-right">Rows</th>
                <th className="px-5 py-3">Date Range</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {datasets.map((ds) => (
                <tr key={ds.id}>
                  <td className="px-5 py-3 font-semibold text-slate-900 dark:text-white">
                    <div className="flex items-center gap-2">
                      <Database className="h-4 w-4 text-brand-500" />
                      {ds.name}
                    </div>
                  </td>
                  <td className="px-5 py-3 font-mono">{ds.source_type}</td>
                  <td className="px-5 py-3">
                    <Badge variant={ds.is_demo ? "demo" : "success"}>
                      {ds.is_demo ? "DEMO" : "REAL"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3 text-right">{ds.row_count.toLocaleString()}</td>
                  <td className="px-5 py-3">
                    {formatDate(ds.date_range_start)} – {formatDate(ds.date_range_end)}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button onClick={() => setActiveDatasetId(ds.id)} className="text-xs font-semibold text-brand-600 hover:underline dark:text-brand-400">
                        Use
                      </button>
                      <button onClick={() => handleDeleteDataset(ds.id)} className="text-slate-400 hover:text-rose-500">
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* ETL Job History & Quality Logs */}
      <div className="grid gap-6 xl:grid-cols-2">
        <div className="surface-card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">ETL Job History</h2>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {jobs.map((j) => (
              <button
                key={j.id}
                onClick={() => inspectJob(j.id)}
                className="flex w-full items-center justify-between gap-3 px-5 py-3 text-left text-xs transition hover:bg-slate-50 dark:hover:bg-slate-800/40"
              >
                <div>
                  <Badge
                    variant={
                      j.status === "completed"
                        ? "success"
                        : j.status === "completed_with_warnings"
                          ? "warning"
                          : j.status === "failed"
                            ? "danger"
                            : "neutral"
                    }
                  >
                    {j.status.replace(/_/g, " ")}
                  </Badge>
                  <p className="mt-1 text-slate-500">
                    Loaded <strong>{j.rows_loaded.toLocaleString()}</strong> · Dropped {j.rows_dropped} · Dups {j.duplicates_removed}
                  </p>
                </div>
                <span className="text-[11px] text-slate-400">{j.duration_ms ? `${(j.duration_ms / 1000).toFixed(2)}s` : "—"}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="surface-card p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
            Data Quality Audit Logs
          </h2>
          {selectedJob?.quality_logs && selectedJob.quality_logs.length > 0 ? (
            <div className="space-y-2.5">
              {selectedJob.quality_logs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 text-xs dark:border-slate-800 dark:bg-slate-800/40"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-slate-900 dark:text-white">
                      {log.rule_name}
                    </span>
                    <Badge variant={log.severity === "error" ? "danger" : log.severity === "warning" ? "warning" : "neutral"}>
                      {log.severity} ({log.affected_rows})
                    </Badge>
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-400">{log.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-10 text-center text-xs text-slate-400">
              Click an ETL job on the left to inspect its data quality logs.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

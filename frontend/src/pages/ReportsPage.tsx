import { Download, FileSpreadsheet, FileText, Loader2, Table } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "../components/Badge";
import { EmptyDatasetState, ErrorState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { formatDate } from "../lib/format";

interface ReportRecord {
  id: string;
  dataset_id: string;
  report_type: string;
  file_format: "pdf" | "csv" | "xlsx";
  filters_json: {
    start_date?: string | null;
    end_date?: string | null;
    region?: string | null;
    filename?: string;
  };
  created_at: string;
}

const REPORT_TYPES = [
  { id: "executive_summary", label: "Executive Summary Report", desc: "KPIs, P&L, regional & category breakdown, top products, inventory snapshot" },
  { id: "sales_orders", label: "Sales Orders Ledger", desc: "Filtered transaction-level order export (up to 5,000 rows)" },
  { id: "customer_rfm", label: "Customer RFM Profiles", desc: "RFM scores, segments, estimated CLV, and churn risk indicators" },
  { id: "inventory_status", label: "Inventory Health & Reorder", desc: "Stock levels, turnover, days of supply, and reorder quantities" },
];

export function ReportsPage() {
  const { activeDataset } = useDataset();
  const [reportType, setReportType] = useState("executive_summary");
  const [fileFormat, setFileFormat] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [region, setRegion] = useState("");
  const [regions, setRegions] = useState<string[]>([]);
  const [history, setHistory] = useState<ReportRecord[]>([]);
  const [generating, setGenerating] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    if (!activeDataset) return;
    const { data } = await api.get<ReportRecord[]>(`/reports/${activeDataset.id}/history`);
    setHistory(data);
  }, [activeDataset]);

  useEffect(() => {
    if (!activeDataset) return;
    loadHistory();
    api
      .get<{ regions: string[] }>(`/analytics/${activeDataset.id}/sales/filters`)
      .then((res) => setRegions(res.data.regions))
      .catch(() => setRegions([]));
  }, [activeDataset, loadHistory]);

  if (!activeDataset) return <EmptyDatasetState />;

  const triggerDownload = async (record: ReportRecord) => {
    setDownloadingId(record.id);
    try {
      const response = await api.get(`/reports/${activeDataset.id}/download/${record.id}`, {
        responseType: "blob",
      });
      const blob = new Blob([response.data]);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = record.filters_json?.filename || `tadbeeriq_${record.report_type}.${record.file_format}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setDownloadingId(null);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      const payload: Record<string, string> = {
        report_type: reportType,
        file_format: fileFormat,
      };
      if (startDate) payload.start_date = startDate;
      if (endDate) payload.end_date = endDate;
      if (region) payload.region = region;

      const { data } = await api.post<ReportRecord>(`/reports/${activeDataset.id}/export`, payload);
      await loadHistory();
      await triggerDownload(data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b-2 border-ink pb-4 dark:border-slate-700">
        <span className="swiss-index">[09 // EXPORTS &amp; AUDIT]</span>
        <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-tight text-ink dark:text-paper">
          Automated Reporting &amp; Exports
        </h1>
        <p className="mt-1 font-mono text-xs text-ink-muted dark:text-slate-400">
          Generate downloadable executive PDF briefs, multi-sheet Excel workbooks (.xlsx), and filtered CSVs.
        </p>
      </div>

      {error && <ErrorState message={error} />}

      <form onSubmit={handleGenerate} className="surface-card space-y-5 p-6">
        <div className="grid gap-3 md:grid-cols-2">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.id}
              type="button"
              onClick={() => setReportType(rt.id)}
              className={`border-2 p-4 text-left transition ${
                reportType === rt.id
                  ? "border-ink bg-sci text-white shadow-brutal-sm"
                  : "border-ink bg-paper hover:bg-paper-dim dark:border-slate-700 dark:bg-ink-800 dark:text-paper"
              }`}
            >
              <p className="font-display text-sm font-bold uppercase">{rt.label}</p>
              <p className={`mt-1 font-mono text-[11px] ${reportType === rt.id ? "text-white/85" : "text-ink-muted dark:text-slate-400"}`}>
                {rt.desc}
              </p>
            </button>
          ))}
        </div>

        <div className="grid gap-4 border-t-2 border-hairline pt-5 sm:grid-cols-2 lg:grid-cols-4 dark:border-slate-800">
          <div>
            <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted">
              Format
            </label>
            <div className="grid grid-cols-3 border-2 border-ink">
              {[
                { id: "pdf", label: "PDF", icon: FileText },
                { id: "xlsx", label: "XLSX", icon: FileSpreadsheet },
                { id: "csv", label: "CSV", icon: Table },
              ].map((fmt) => (
                <button
                  key={fmt.id}
                  type="button"
                  onClick={() => setFileFormat(fmt.id as "pdf" | "xlsx" | "csv")}
                  className={`flex items-center justify-center gap-1 py-2 font-mono text-[11px] font-bold transition ${
                    fileFormat === fmt.id ? "bg-ink text-white" : "bg-paper-pure text-ink hover:bg-paper-dim"
                  }`}
                >
                  {fmt.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted">
              Start Date
            </label>
            <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="input-field" />
          </div>

          <div>
            <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted">
              End Date
            </label>
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="input-field" />
          </div>

          <div>
            <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted">
              Region Filter
            </label>
            <select value={region} onChange={(e) => setRegion(e.target.value)} className="input-field">
              <option value="">All Regions</option>
              {regions.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex items-center justify-between pt-1">
          <p className="font-mono text-[10px] uppercase tracking-wider text-ink-muted">
            PDF layout always includes executive KPIs, P&amp;L, regions, categories, top 5 SKUs &amp; inventory.
          </p>
          <button type="submit" disabled={generating} className="btn-primary px-6 py-3">
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            Generate &amp; Download
          </button>
        </div>
      </form>

      {/* Audit History */}
      <div className="surface-card overflow-hidden">
        <div className="border-b-2 border-ink bg-paper px-5 py-3 dark:border-slate-700 dark:bg-ink-800">
          <h2 className="font-display text-sm font-bold uppercase text-ink dark:text-paper">
            Export Audit Trail ({history.length})
          </h2>
        </div>
        {history.length === 0 ? (
          <p className="py-10 text-center font-mono text-xs text-ink-muted">
            No exports generated for this dataset yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="bg-ink text-[10px] font-bold uppercase tracking-wider text-paper">
                <tr>
                  <th className="px-5 py-2.5">Report Type</th>
                  <th className="px-5 py-2.5">Format</th>
                  <th className="px-5 py-2.5">Filters</th>
                  <th className="px-5 py-2.5">Generated</th>
                  <th className="px-5 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline dark:divide-slate-800">
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="px-5 py-3 font-bold uppercase text-ink dark:text-paper">
                      {h.report_type.replace(/_/g, " ")}
                    </td>
                    <td className="px-5 py-3">
                      <Badge variant={h.file_format === "pdf" ? "danger" : h.file_format === "xlsx" ? "success" : "brand"}>
                        {h.file_format.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-ink-muted">
                      {h.filters_json?.region || "All regions"} ·{" "}
                      {h.filters_json?.start_date || "Start"} → {h.filters_json?.end_date || "End"}
                    </td>
                    <td className="px-5 py-3 text-ink-muted">{formatDate(h.created_at)}</td>
                    <td className="px-5 py-3 text-right">
                      <button
                        onClick={() => triggerDownload(h)}
                        disabled={downloadingId === h.id}
                        className="btn-secondary px-3 py-1 text-[10px]"
                      >
                        {downloadingId === h.id ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Download className="h-3 w-3" />
                        )}
                        Download
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

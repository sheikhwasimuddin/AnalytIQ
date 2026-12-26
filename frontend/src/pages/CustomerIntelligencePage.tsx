import { Repeat, ShieldAlert, Users, Wallet } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "../components/Badge";
import { ChartCard } from "../components/ChartCard";
import { DataTable, type ColumnDef } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyDatasetState, ErrorState, LoadingState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { CHART_COLORS, formatCurrency, formatNumber, formatPct } from "../lib/format";
import type { CustomerRFMRow, CustomerSummary, PaginatedResponse } from "../types/api";

const COHORT_MONTHS = ["M0", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10", "M11"];

function heatColor(pct: number | undefined): string {
  if (pct === undefined) return "bg-transparent";
  if (pct >= 70) return "bg-brand-600 text-white";
  if (pct >= 50) return "bg-brand-500/85 text-white";
  if (pct >= 35) return "bg-brand-400/70 text-slate-900 dark:text-white";
  if (pct >= 20) return "bg-brand-300/55 text-slate-900 dark:text-white";
  if (pct >= 10) return "bg-brand-200/50 text-slate-800 dark:text-slate-100";
  return "bg-brand-100/40 text-slate-700 dark:bg-slate-800/70 dark:text-slate-300";
}

export function CustomerIntelligencePage() {
  const { activeDataset } = useDataset();
  const [summary, setSummary] = useState<CustomerSummary | null>(null);
  const [rfmPage, setRfmPage] = useState<PaginatedResponse<CustomerRFMRow> | null>(null);
  const [loading, setLoading] = useState(false);
  const [tableLoading, setTableLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [segmentFilter, setSegmentFilter] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("monetary");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const loadSummary = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<CustomerSummary>(`/analytics/${activeDataset.id}/customers/summary`);
      setSummary(res.data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [activeDataset]);

  const loadRfm = useCallback(async () => {
    if (!activeDataset) return;
    setTableLoading(true);
    try {
      const params: Record<string, string | number> = {
        page,
        page_size: 10,
        sort_by: sortBy,
        sort_dir: sortDir,
      };
      if (segmentFilter) params.segment = segmentFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get<PaginatedResponse<CustomerRFMRow>>(
        `/analytics/${activeDataset.id}/customers/rfm`,
        { params }
      );
      setRfmPage(res.data);
    } finally {
      setTableLoading(false);
    }
  }, [activeDataset, page, sortBy, sortDir, segmentFilter, search]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    const t = setTimeout(loadRfm, 200);
    return () => clearTimeout(t);
  }, [loadRfm]);

  if (!activeDataset) return <EmptyDatasetState />;

  const handleSort = (key: string) => {
    if (sortBy === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortBy(key);
      setSortDir("desc");
    }
  };

  const columns: ColumnDef<CustomerRFMRow>[] = [
    {
      key: "external_customer_id",
      header: "Customer",
      render: (r) => (
        <div>
          <p className="font-semibold text-slate-900 dark:text-white">
            {r.full_name || r.external_customer_id}
          </p>
          <p className="font-mono text-[10px] text-slate-400">{r.external_customer_id}</p>
        </div>
      ),
    },
    { key: "region", header: "Region", render: (r) => r.region },
    {
      key: "rfm_segment",
      header: "RFM Segment",
      render: (r) => (
        <Badge
          variant={
            r.rfm_segment === "Champions" || r.rfm_segment === "Loyal Customers"
              ? "success"
              : r.rfm_segment === "At Risk" || r.rfm_segment === "Cannot Lose Them"
                ? "danger"
                : r.rfm_segment === "Hibernating"
                  ? "warning"
                  : "brand"
          }
        >
          {r.rfm_segment} ({r.rfm_code})
        </Badge>
      ),
    },
    { key: "recency_days", header: "Recency", sortable: true, align: "right", render: (r) => `${r.recency_days}d` },
    { key: "frequency", header: "Orders", sortable: true, align: "right", render: (r) => r.frequency },
    { key: "monetary", header: "Spend", sortable: true, align: "right", render: (r) => formatCurrency(r.monetary) },
    { key: "estimated_clv", header: "Est. CLV", sortable: true, align: "right", render: (r) => formatCurrency(r.estimated_clv) },
    {
      key: "churn_risk_score",
      header: "Churn Risk",
      sortable: true,
      align: "right",
      render: (r) => (
        <Badge variant={r.churn_risk_score >= 0.7 ? "danger" : r.churn_risk_score >= 0.4 ? "warning" : "success"}>
          {formatPct(r.churn_risk_score * 100, 0)}
        </Badge>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Customer Intelligence
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          PostgreSQL NTILE(5) RFM segmentation, lifetime value estimation, and retention cohorts
        </p>
      </div>

      {loading && !summary ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadSummary} />
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Buying Customers"
              value={formatNumber(summary.total_customers)}
              subtitle={`${formatNumber(summary.active_customers)} active (≤90d)`}
              icon={Users}
              accent="brand"
            />
            <KpiCard
              title="Repeat Purchase Rate"
              value={formatPct(summary.repeat_purchase_rate_pct)}
              subtitle={`${summary.avg_orders_per_customer.toFixed(1)} avg orders/customer`}
              icon={Repeat}
              accent="emerald"
            />
            <KpiCard
              title="Estimated Avg CLV"
              value={formatCurrency(summary.avg_clv)}
              subtitle="historical velocity model"
              icon={Wallet}
              accent="sky"
            />
            <KpiCard
              title="Inactivity / Churn Est."
              value={formatPct(summary.churn_rate_estimate_pct)}
              subtitle="no order in last 90d"
              icon={ShieldAlert}
              accent="rose"
            />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard title="Revenue by RFM Segment" subtitle="Total historical spend per segment">
              <div className="h-[300px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.segments} layout="vertical" margin={{ left: 16, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis type="number" tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis type="category" dataKey="segment" width={125} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <Tooltip
                      formatter={(v: number) => formatCurrency(v)}
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid #334155",
                        backgroundColor: "#0f172a",
                        color: "#f8fafc",
                        fontSize: 12,
                      }}
                    />
                    <Bar dataKey="total_revenue" name="Revenue" radius={[0, 6, 6, 0]}>
                      {summary.segments.map((_, i) => (
                        <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Segment Snapshot" subtitle="Click a segment below to filter the table">
              <div className="grid max-h-[300px] gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2">
                {summary.segments.map((seg) => (
                  <button
                    key={seg.segment}
                    onClick={() => {
                      setSegmentFilter((cur) => (cur === seg.segment ? "" : seg.segment));
                      setPage(1);
                    }}
                    className={`rounded-xl border p-3 text-left transition ${
                      segmentFilter === seg.segment
                        ? "border-brand-500 bg-brand-50/70 dark:bg-brand-500/15"
                        : "border-slate-200/80 bg-slate-50/60 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-800/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                        {seg.segment}
                      </span>
                      <Badge variant="neutral">{seg.customers}</Badge>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                      <span>CLV {formatCurrency(seg.avg_estimated_clv, true)}</span>
                      <span>{seg.avg_frequency.toFixed(1)} ord · {seg.avg_recency_days.toFixed(0)}d</span>
                    </div>
                  </button>
                ))}
              </div>
            </ChartCard>
          </div>

          {/* Cohort retention heatmap */}
          <ChartCard
            title="Monthly Customer Cohort Retention (%)"
            subtitle="Share of each acquisition cohort returning in subsequent months (M0–M11)"
          >
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] border-separate border-spacing-1 text-xs">
                <thead>
                  <tr className="text-[11px] text-slate-400">
                    <th className="px-2 py-1 text-left font-semibold">Cohort</th>
                    <th className="px-2 py-1 text-right font-semibold">Size</th>
                    {COHORT_MONTHS.map((m) => (
                      <th key={m} className="px-1 py-1 text-center font-semibold">
                        {m}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {summary.cohorts.map((c) => (
                    <tr key={c.cohort_month}>
                      <td className="whitespace-nowrap px-2 py-1 font-mono font-medium text-slate-700 dark:text-slate-300">
                        {c.cohort_month}
                      </td>
                      <td className="px-2 py-1 text-right text-slate-500 dark:text-slate-400">
                        {c.cohort_size}
                      </td>
                      {COHORT_MONTHS.map((m) => {
                        const val = c.retention_by_month[m];
                        return (
                          <td key={m} className="p-0">
                            <div
                              className={`flex h-8 items-center justify-center rounded-md text-[11px] font-semibold ${heatColor(val)}`}
                            >
                              {val !== undefined ? `${val.toFixed(0)}%` : ""}
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </ChartCard>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Customer RFM Profiles
              </h2>
              {segmentFilter && (
                <button
                  onClick={() => setSegmentFilter("")}
                  className="text-xs font-semibold text-brand-600 hover:underline dark:text-brand-400"
                >
                  Clear segment filter ({segmentFilter})
                </button>
              )}
            </div>
            <DataTable
              columns={columns}
              rows={rfmPage?.items ?? []}
              rowKey={(r) => r.customer_id}
              loading={tableLoading}
              page={rfmPage?.page ?? 1}
              totalPages={rfmPage?.total_pages ?? 1}
              totalItems={rfmPage?.total}
              onPageChange={setPage}
              sortBy={sortBy}
              sortDir={sortDir}
              onSort={handleSort}
              search={search}
              onSearchChange={(val) => {
                setSearch(val);
                setPage(1);
              }}
              searchPlaceholder="Search customer name or ID..."
            />
          </div>
        </>
      ) : null}
    </div>
  );
}

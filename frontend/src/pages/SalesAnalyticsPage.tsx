import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "../components/Badge";
import { ChartCard } from "../components/ChartCard";
import { DataTable, type ColumnDef } from "../components/DataTable";
import { EmptyDatasetState, ErrorState, LoadingState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { formatCurrency, formatDate, formatNumber, formatPct } from "../lib/format";
import type { OrderTableRow, PaginatedResponse, SalesFilters, SalesOverview } from "../types/api";

export function SalesAnalyticsPage() {
  const { activeDataset } = useDataset();
  const [filters, setFilters] = useState<SalesFilters | null>(null);
  const [region, setRegion] = useState("");
  const [category, setCategory] = useState("");
  const [overview, setOverview] = useState<SalesOverview | null>(null);
  const [orders, setOrders] = useState<PaginatedResponse<OrderTableRow> | null>(null);
  const [loading, setLoading] = useState(false);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("order_date");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  useEffect(() => {
    if (!activeDataset) return;
    api
      .get<SalesFilters>(`/analytics/${activeDataset.id}/sales/filters`)
      .then((res) => setFilters(res.data))
      .catch(() => setFilters(null));
  }, [activeDataset]);

  const loadOverview = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { top_n: 8 };
      if (region) params.region = region;
      if (category) params.category = category;
      const res = await api.get<SalesOverview>(`/analytics/${activeDataset.id}/sales/overview`, {
        params,
      });
      setOverview(res.data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [activeDataset, region, category]);

  const loadOrders = useCallback(async () => {
    if (!activeDataset) return;
    setOrdersLoading(true);
    try {
      const params: Record<string, string | number> = {
        page,
        page_size: 10,
        sort_by: sortBy,
        sort_dir: sortDir,
      };
      if (region) params.region = region;
      if (search.trim()) params.search = search.trim();
      const res = await api.get<PaginatedResponse<OrderTableRow>>(
        `/analytics/${activeDataset.id}/sales/orders`,
        { params }
      );
      setOrders(res.data);
    } finally {
      setOrdersLoading(false);
    }
  }, [activeDataset, page, sortBy, sortDir, region, search]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    const t = setTimeout(loadOrders, 200);
    return () => clearTimeout(t);
  }, [loadOrders]);

  if (!activeDataset) return <EmptyDatasetState />;

  const handleSort = (key: string) => {
    if (sortBy === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortBy(key);
      setSortDir("desc");
    }
  };

  const orderColumns: ColumnDef<OrderTableRow>[] = [
    {
      key: "external_order_id",
      header: "Order ID",
      render: (r) => (
        <span className="font-mono font-semibold text-slate-900 dark:text-white">
          {r.external_order_id}
          {r.is_anomaly_flag && (
            <Badge variant="danger" className="ml-2">
              Outlier
            </Badge>
          )}
        </span>
      ),
    },
    { key: "order_date", header: "Date", sortable: true, render: (r) => formatDate(r.order_date) },
    { key: "customer_name", header: "Customer", render: (r) => r.customer_name || r.external_customer_id || "—" },
    { key: "region", header: "Region", sortable: true, render: (r) => r.region },
    { key: "channel", header: "Channel", render: (r) => r.channel },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (r) => (
        <Badge
          variant={
            r.status === "delivered"
              ? "success"
              : r.status === "cancelled"
                ? "danger"
                : r.status === "returned"
                  ? "warning"
                  : "neutral"
          }
        >
          {r.status}
        </Badge>
      ),
    },
    {
      key: "net_revenue",
      header: "Revenue",
      sortable: true,
      align: "right",
      render: (r) => <span className="font-semibold">{formatCurrency(r.net_revenue)}</span>,
    },
    {
      key: "profit",
      header: "Profit",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className={r.profit >= 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600"}>
          {formatCurrency(r.profit)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Sales Analytics
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            MoM &amp; YoY growth, product winners/laggards, channel mix, and full order ledger
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={region}
            onChange={(e) => {
              setRegion(e.target.value);
              setPage(1);
            }}
            className="input-field w-auto py-2 text-xs"
          >
            <option value="">All Regions</option>
            {filters?.regions.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="input-field w-auto py-2 text-xs"
          >
            <option value="">All Categories</option>
            {filters?.categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && !overview ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOverview} />
      ) : overview ? (
        <>
          <div className="grid gap-6 xl:grid-cols-3">
            <ChartCard
              title="Monthly Revenue & MoM Growth"
              subtitle="Windowed LAG() month-over-month percentage change"
              className="xl:col-span-2"
            >
              <div className="h-[310px]">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={overview.monthly_series}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis
                      yAxisId="left"
                      tickFormatter={(v) => formatCurrency(v, true)}
                      tick={{ fontSize: 11 }}
                      stroke="#94a3b8"
                      width={64}
                    />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      tickFormatter={(v) => `${v}%`}
                      tick={{ fontSize: 11 }}
                      stroke="#f59e0b"
                      width={48}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid #334155",
                        backgroundColor: "#0f172a",
                        color: "#f8fafc",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar yAxisId="left" dataKey="revenue" name="Revenue ($)" fill="#6366f1" radius={[5, 5, 0, 0]} />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="growth_pct"
                      name="MoM Growth (%)"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={{ r: 2.5 }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Yearly Comparison" subtitle="Annual revenue & YoY change">
              <div className="space-y-3">
                {overview.yearly_comparison.map((y) => (
                  <div
                    key={y.year}
                    className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-800/40"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-bold text-slate-900 dark:text-white">{y.year}</span>
                      {y.yoy_growth_pct !== null && (
                        <Badge variant={y.yoy_growth_pct >= 0 ? "success" : "danger"}>
                          {y.yoy_growth_pct >= 0 ? "+" : ""}
                          {formatPct(y.yoy_growth_pct)} YoY
                        </Badge>
                      )}
                    </div>
                    <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
                      <div>
                        <p className="text-slate-400">Revenue</p>
                        <p className="font-semibold text-slate-900 dark:text-white">
                          {formatCurrency(y.revenue, true)}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-400">Orders</p>
                        <p className="font-semibold text-slate-900 dark:text-white">
                          {formatNumber(y.orders)}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-400">Margin</p>
                        <p className="font-semibold text-emerald-600 dark:text-emerald-400">
                          {formatPct(y.profit_margin_pct)}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ChartCard>
          </div>

          {/* Best vs Worst products */}
          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard title="Top Performing Products" subtitle="Highest net revenue SKUs">
              <div className="h-[290px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={overview.top_products} layout="vertical" margin={{ left: 10, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis type="number" tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis
                      type="category"
                      dataKey="product_name"
                      width={135}
                      tick={{ fontSize: 11 }}
                      stroke="#94a3b8"
                    />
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
                    <Bar dataKey="revenue" name="Revenue" fill="#10b981" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Lowest Performing Products" subtitle="Lowest net revenue SKUs (opportunities)">
              <div className="h-[290px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={overview.worst_products} layout="vertical" margin={{ left: 10, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis type="number" tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis
                      type="category"
                      dataKey="product_name"
                      width={135}
                      tick={{ fontSize: 11 }}
                      stroke="#94a3b8"
                    />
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
                    <Bar dataKey="revenue" name="Revenue" fill="#f59e0b" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          {/* Orders table */}
          <div className="space-y-3">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Order Ledger</h2>
            <DataTable
              columns={orderColumns}
              rows={orders?.items ?? []}
              rowKey={(r) => r.id}
              loading={ordersLoading}
              page={orders?.page ?? 1}
              totalPages={orders?.total_pages ?? 1}
              totalItems={orders?.total}
              onPageChange={setPage}
              sortBy={sortBy}
              sortDir={sortDir}
              onSort={handleSort}
              search={search}
              onSearchChange={(val) => {
                setSearch(val);
                setPage(1);
              }}
              searchPlaceholder="Search order ID or customer..."
            />
          </div>
        </>
      ) : null}
    </div>
  );
}

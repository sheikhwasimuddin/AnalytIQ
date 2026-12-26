import {
  DollarSign,
  Percent,
  ShoppingCart,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "../components/Badge";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { EmptyDatasetState, ErrorState, LoadingState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { CHART_COLORS, formatCurrency, formatDate, formatNumber, formatPct } from "../lib/format";
import type { ExecutiveSummary } from "../types/api";

export function ExecutiveDashboardPage() {
  const { activeDataset } = useDataset();
  const [data, setData] = useState<ExecutiveSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [granularity, setGranularity] = useState<"month" | "quarter" | "week">("month");

  const load = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { granularity };
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
      const res = await api.get<ExecutiveSummary>(
        `/analytics/${activeDataset.id}/executive/summary`,
        { params }
      );
      setData(res.data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [activeDataset, startDate, endDate, granularity]);

  useEffect(() => {
    load();
  }, [load]);

  if (!activeDataset) return <EmptyDatasetState />;

  return (
    <div className="space-y-6">
      {/* Header & filters */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Executive Overview
            </h1>
            {data && (
              <Badge variant={data.meta.is_demo ? "demo" : "success"}>
                {data.meta.is_demo ? "Synthetic Demo" : "Uploaded Data"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {data?.meta.start_date && data?.meta.end_date
              ? `Live PostgreSQL metrics · ${formatDate(data.meta.start_date)} – ${formatDate(data.meta.end_date)}`
              : "Live SQL-driven KPIs across your active dataset"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="input-field w-auto py-2 text-xs"
            aria-label="Start date"
          />
          <span className="text-xs text-slate-400">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="input-field w-auto py-2 text-xs"
            aria-label="End date"
          />
          <select
            value={granularity}
            onChange={(e) => setGranularity(e.target.value as "month" | "quarter" | "week")}
            className="input-field w-auto py-2 text-xs"
          >
            <option value="month">Monthly</option>
            <option value="quarter">Quarterly</option>
            <option value="week">Weekly</option>
          </select>
          {(startDate || endDate) && (
            <button
              onClick={() => {
                setStartDate("");
                setEndDate("");
              }}
              className="btn-secondary py-2 text-xs"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {loading && !data ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : data ? (
        <>
          {/* KPI grid */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
            <KpiCard
              title="Net Revenue"
              value={formatCurrency(data.total_revenue.current, true)}
              changePct={data.total_revenue.change_pct}
              subtitle="vs prev period"
              icon={DollarSign}
              accent="brand"
            />
            <KpiCard
              title="Gross Profit"
              value={formatCurrency(data.total_profit.current, true)}
              changePct={data.total_profit.change_pct}
              subtitle="vs prev period"
              icon={TrendingUp}
              accent="emerald"
            />
            <KpiCard
              title="Profit Margin"
              value={formatPct(data.profit_margin_pct.current, 1)}
              changePct={data.profit_margin_pct.change_pct}
              subtitle="gross margin"
              icon={Percent}
              accent="sky"
            />
            <KpiCard
              title="Total Orders"
              value={formatNumber(data.total_orders.current)}
              changePct={data.total_orders.change_pct}
              subtitle="excl. cancelled"
              icon={ShoppingCart}
              accent="amber"
            />
            <KpiCard
              title="Customers"
              value={formatNumber(data.unique_customers.current)}
              changePct={data.unique_customers.change_pct}
              subtitle="active buyers"
              icon={Users}
              accent="purple"
            />
            <KpiCard
              title="Avg Order Value"
              value={formatCurrency(data.average_order_value.current)}
              changePct={data.average_order_value.change_pct}
              subtitle="per order"
              icon={Wallet}
              accent="rose"
            />
          </div>

          {/* Primary trend chart */}
          <ChartCard
            title="Revenue & Gross Profit Trend"
            subtitle="Time-series aggregation queried directly from PostgreSQL orders"
          >
            <div className="h-[340px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.revenue_trend} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="profGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                  <YAxis
                    tickFormatter={(v) => formatCurrency(v, true)}
                    tick={{ fontSize: 11 }}
                    stroke="#94a3b8"
                    width={68}
                  />
                  <Tooltip
                    formatter={(value: number, name: string) => [formatCurrency(value), name]}
                    contentStyle={{
                      borderRadius: 12,
                      border: "1px solid #334155",
                      backgroundColor: "#0f172a",
                      color: "#f8fafc",
                      fontSize: 12,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Area
                    type="monotone"
                    dataKey="revenue"
                    name="Net Revenue"
                    stroke="#6366f1"
                    strokeWidth={2.5}
                    fill="url(#revGrad)"
                  />
                  <Area
                    type="monotone"
                    dataKey="profit"
                    name="Gross Profit"
                    stroke="#10b981"
                    strokeWidth={2.2}
                    fill="url(#profGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          {/* Regional & Category */}
          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard title="Regional Performance" subtitle="Revenue vs gross profit by region">
              <div className="h-[300px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.regional_performance} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis
                      tickFormatter={(v) => formatCurrency(v, true)}
                      tick={{ fontSize: 11 }}
                      stroke="#94a3b8"
                      width={64}
                    />
                    <Tooltip
                      formatter={(value: number, name: string) => [formatCurrency(value), name]}
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid #334155",
                        backgroundColor: "#0f172a",
                        color: "#f8fafc",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="revenue" name="Revenue" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="profit" name="Profit" fill="#10b981" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Revenue Share by Category" subtitle="Contribution across product categories">
              <div className="grid h-[300px] items-center gap-4 sm:grid-cols-2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.category_performance}
                      dataKey="revenue"
                      nameKey="name"
                      innerRadius={58}
                      outerRadius={95}
                      paddingAngle={3}
                    >
                      {data.category_performance.map((_, idx) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value: number) => formatCurrency(value)}
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid #334155",
                        backgroundColor: "#0f172a",
                        color: "#f8fafc",
                        fontSize: 12,
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
                <div className="space-y-2.5 overflow-y-auto pr-2">
                  {data.category_performance.map((cat, idx) => (
                    <div key={cat.name} className="flex items-center justify-between gap-2 text-xs">
                      <div className="flex min-w-0 items-center gap-2">
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                        />
                        <span className="truncate font-medium text-slate-700 dark:text-slate-300">
                          {cat.name}
                        </span>
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="font-semibold text-slate-900 dark:text-white">
                          {formatCurrency(cat.revenue, true)}
                        </p>
                        <p className="text-[11px] text-slate-400">{formatPct(cat.revenue_share_pct)}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </ChartCard>
          </div>
        </>
      ) : null}
    </div>
  );
}

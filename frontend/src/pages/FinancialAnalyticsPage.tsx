import { DollarSign, Percent, Receipt, TrendingUp } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import { EmptyDatasetState, ErrorState, LoadingState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { CHART_COLORS, formatCurrency, formatPct } from "../lib/format";
import type { FinancialSummary } from "../types/api";

export function FinancialAnalyticsPage() {
  const { activeDataset } = useDataset();
  const [data, setData] = useState<FinancialSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<FinancialSummary>(`/analytics/${activeDataset.id}/financial/summary`);
      setData(res.data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [activeDataset]);

  useEffect(() => {
    load();
  }, [load]);

  if (!activeDataset) return <EmptyDatasetState />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Financial Analytics
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Revenue, COGS, operating expenses, gross &amp; net profit margins, and category profitability
        </p>
      </div>

      {loading && !data ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard title="Net Revenue" value={formatCurrency(data.net_revenue, true)} subtitle={`Discounts: ${formatCurrency(data.total_discounts, true)}`} icon={DollarSign} accent="brand" />
            <KpiCard title="Gross Profit" value={formatCurrency(data.gross_profit, true)} subtitle={`Gross Margin: ${formatPct(data.gross_margin_pct)}`} icon={TrendingUp} accent="emerald" />
            <KpiCard title="Operating Expenses" value={formatCurrency(data.operating_expenses, true)} subtitle={data.has_expense_data ? "from expenses ledger" : "no opex uploaded"} icon={Receipt} accent="amber" />
            <KpiCard title="Net Profit" value={formatCurrency(data.net_profit, true)} subtitle={`Net Margin: ${formatPct(data.net_margin_pct)}`} icon={Percent} accent="sky" />
          </div>

          <ChartCard title="Monthly P&L Statement Trend" subtitle="Net Revenue, COGS, Operating Expenses, and Net Profit">
            <div className="h-[340px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={data.monthly_pnl}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                  <YAxis tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" width={68} />
                  <Tooltip
                    formatter={(v: number, name: string) => [formatCurrency(v), name]}
                    contentStyle={{
                      borderRadius: 12,
                      border: "1px solid #334155",
                      backgroundColor: "#0f172a",
                      color: "#f8fafc",
                      fontSize: 12,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="net_revenue" name="Net Revenue" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="operating_expenses" name="OpEx" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  <Line type="monotone" dataKey="net_profit" name="Net Profit" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3 }} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard title="Category Profitability & Margin" subtitle="Gross profit contribution by category">
              <div className="h-[300px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.category_profitability} margin={{ left: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                    <YAxis tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" width={64} />
                    <Tooltip
                      formatter={(v: number, name: string) => [formatCurrency(v), name]}
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid #334155",
                        backgroundColor: "#0f172a",
                        color: "#f8fafc",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="revenue" name="Revenue" fill="#6366f1" radius={[5, 5, 0, 0]} />
                    <Bar dataKey="profit" name="Gross Profit" fill="#10b981" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Operating Expense Breakdown" subtitle={data.has_expense_data ? "Allocation across expense categories" : "No expense rows in this dataset"}>
              {data.expense_breakdown.length > 0 ? (
                <div className="grid h-[300px] items-center gap-4 sm:grid-cols-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={data.expense_breakdown} dataKey="total_amount" nameKey="category" innerRadius={56} outerRadius={92} paddingAngle={3}>
                        {data.expense_breakdown.map((_, i) => (
                          <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(v: number) => formatCurrency(v)} />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="space-y-2.5">
                    {data.expense_breakdown.map((e, i) => (
                      <div key={e.category} className="flex items-center justify-between gap-2 text-xs">
                        <div className="flex min-w-0 items-center gap-2">
                          <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} />
                          <span className="truncate text-slate-700 dark:text-slate-300">{e.category}</span>
                        </div>
                        <span className="shrink-0 font-semibold text-slate-900 dark:text-white">
                          {formatPct(e.share_pct)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="flex h-[300px] items-center justify-center text-xs text-slate-400">
                  No operating expense rows found for this dataset.
                </div>
              )}
            </ChartCard>
          </div>
        </>
      ) : null}
    </div>
  );
}

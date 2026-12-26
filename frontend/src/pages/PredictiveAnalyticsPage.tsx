import { AlertTriangle, BrainCircuit, Loader2, Play, ShieldAlert, TrendingUp } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "../components/Badge";
import { ChartCard } from "../components/ChartCard";
import { EmptyDatasetState, ErrorState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { formatCurrency, formatDate, formatPct } from "../lib/format";
import type { MLModelRunSummary, MLRunDetail, PaginatedResponse } from "../types/api";

type Tab = "forecast" | "churn" | "anomaly";

export function PredictiveAnalyticsPage() {
  const { activeDataset } = useDataset();
  const [tab, setTab] = useState<Tab>("forecast");
  const [runs, setRuns] = useState<MLModelRunSummary[]>([]);
  const [forecastRun, setForecastRun] = useState<MLRunDetail | null>(null);
  const [churnRun, setChurnRun] = useState<MLRunDetail | null>(null);
  const [anomalyRun, setAnomalyRun] = useState<MLRunDetail | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [horizon, setHorizon] = useState(6);
  const [targetMetric, setTargetMetric] = useState<"revenue" | "demand">("revenue");
  const [contamination, setContamination] = useState(0.03);

  const fetchLatestRuns = useCallback(async () => {
    if (!activeDataset) return;
    try {
      const { data } = await api.get<PaginatedResponse<MLModelRunSummary>>(
        `/ml/${activeDataset.id}/runs?page_size=25`
      );
      setRuns(data.items);

      const f = data.items.find((r) => r.model_type === "sales_forecast" || r.model_type === "demand_forecast");
      const c = data.items.find((r) => r.model_type === "churn_prediction");
      const a = data.items.find((r) => r.model_type === "anomaly_detection");

      const loaders: Promise<void>[] = [];
      if (f && !forecastRun) {
        loaders.push(api.get<MLRunDetail>(`/ml/${activeDataset.id}/runs/${f.id}?limit=200`).then((r) => setForecastRun(r.data)));
      }
      if (c && !churnRun) {
        loaders.push(api.get<MLRunDetail>(`/ml/${activeDataset.id}/runs/${c.id}?limit=100`).then((r) => setChurnRun(r.data)));
      }
      if (a && !anomalyRun) {
        loaders.push(api.get<MLRunDetail>(`/ml/${activeDataset.id}/runs/${a.id}?only_anomalies=true&limit=100`).then((r) => setAnomalyRun(r.data)));
      }
      await Promise.all(loaders);
    } catch (err) {
      setError(extractApiError(err));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeDataset]);

  useEffect(() => {
    setForecastRun(null);
    setChurnRun(null);
    setAnomalyRun(null);
  }, [activeDataset?.id]);

  useEffect(() => {
    fetchLatestRuns();
  }, [fetchLatestRuns]);

  if (!activeDataset) return <EmptyDatasetState />;

  const runForecast = async () => {
    setRunning("forecast");
    setError(null);
    try {
      const { data } = await api.post<MLRunDetail>(`/ml/${activeDataset.id}/forecast`, {
        granularity: "month",
        horizon,
        target_metric: targetMetric,
      });
      setForecastRun(data);
      fetchLatestRuns();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunning(null);
    }
  };

  const runChurn = async () => {
    setRunning("churn");
    setError(null);
    try {
      const { data } = await api.post<MLRunDetail>(`/ml/${activeDataset.id}/churn`, {
        observation_window_days: 90,
        test_size: 0.2,
      });
      setChurnRun(data);
      fetchLatestRuns();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunning(null);
    }
  };

  const runAnomaly = async () => {
    setRunning("anomaly");
    setError(null);
    try {
      const { data } = await api.post<MLRunDetail>(`/ml/${activeDataset.id}/anomalies`, {
        level: "order",
        contamination,
      });
      setAnomalyRun(data);
      fetchLatestRuns();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunning(null);
    }
  };

  const forecastSeries =
    forecastRun?.predictions.map((p) => ({
      date: p.target_date?.slice(0, 7) ?? "",
      actual: p.actual_value,
      predicted: p.predicted_value,
      lower: p.lower_bound,
      upper: p.upper_bound,
      type: p.prediction_type,
    })) ?? [];

  const rocPoints = (churnRun?.evaluation_curves?.roc_curve as { fpr: number; tpr: number }[] | undefined) ?? [];
  const cm = churnRun?.run.metrics?.confusion_matrix as
    | { tn: number; fp: number; fn: number; tp: number }
    | undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Predictive Analytics &amp; ML
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Real out-of-sample evaluation metrics persisted in PostgreSQL (`ml_model_runs` &amp; `predictions`)
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          {[
            { id: "forecast", label: "Forecasting", icon: TrendingUp },
            { id: "churn", label: "Churn (XGBoost)", icon: ShieldAlert },
            { id: "anomaly", label: "Anomalies", icon: AlertTriangle },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as Tab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                  tab === t.id
                    ? "bg-brand-600 text-white shadow-sm"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                }`}
              >
                <Icon className="h-3.5 w-3.5" /> {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {error && <ErrorState message={error} />}

      {/* FORECASTING TAB */}
      {tab === "forecast" && (
        <div className="space-y-6">
          <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={targetMetric}
                onChange={(e) => setTargetMetric(e.target.value as "revenue" | "demand")}
                className="input-field w-auto py-2 text-xs"
              >
                <option value="revenue">Sales Revenue Forecast ($)</option>
                <option value="demand">Unit Demand Forecast (units)</option>
              </select>
              <select
                value={horizon}
                onChange={(e) => setHorizon(Number(e.target.value))}
                className="input-field w-auto py-2 text-xs"
              >
                <option value={3}>3 months horizon</option>
                <option value={6}>6 months horizon</option>
                <option value={12}>12 months horizon</option>
              </select>
            </div>
            <button onClick={runForecast} disabled={running === "forecast"} className="btn-primary py-2 text-xs">
              {running === "forecast" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              Train &amp; Forecast
            </button>
          </div>

          {forecastRun ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Selected Model</p>
                  <p className="mt-1 text-lg font-bold text-slate-900 dark:text-white">
                    {forecastRun.run.algorithm}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Train: {forecastRun.run.training_rows} · Test: {forecastRun.run.test_rows} periods
                  </p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Test RMSE</p>
                  <p className="mt-1 text-lg font-bold text-brand-600 dark:text-brand-400">
                    {forecastRun.run.target_column === "revenue"
                      ? formatCurrency(Number(forecastRun.run.metrics.rmse ?? 0))
                      : Number(forecastRun.run.metrics.rmse ?? 0).toFixed(1)}
                  </p>
                  <p className="text-[11px] text-slate-500">chronological holdout</p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Test MAPE</p>
                  <p className="mt-1 text-lg font-bold text-emerald-600 dark:text-emerald-400">
                    {formatPct(Number(forecastRun.run.metrics.mape_pct ?? 0))}
                  </p>
                  <p className="text-[11px] text-slate-500">lower is better</p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Test R²</p>
                  <p className="mt-1 text-lg font-bold text-slate-900 dark:text-white">
                    {forecastRun.run.metrics.r2 !== null && forecastRun.run.metrics.r2 !== undefined
                      ? Number(forecastRun.run.metrics.r2).toFixed(3)
                      : "—"}
                  </p>
                  <p className="text-[11px] text-slate-500">out-of-sample fit</p>
                </div>
              </div>

              <div className="grid gap-6 xl:grid-cols-3">
                <ChartCard
                  title="Actuals, Backtest & Future Forecast (90% CI)"
                  subtitle={`Target: ${forecastRun.run.target_column} · ${forecastRun.run.metrics.note ?? ""}`}
                  className="xl:col-span-2"
                >
                  <div className="h-[340px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart data={forecastSeries}>
                        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                        <YAxis tick={{ fontSize: 11 }} stroke="#94a3b8" width={68} />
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
                        <Area
                          type="monotone"
                          dataKey="upper"
                          name="90% Upper"
                          stroke="none"
                          fill="#6366f1"
                          fillOpacity={0.12}
                        />
                        <Line type="monotone" dataKey="actual" name="Actual" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3 }} />
                        <Line
                          type="monotone"
                          dataKey="predicted"
                          name="Predicted / Forecast"
                          stroke="#6366f1"
                          strokeWidth={2.5}
                          strokeDasharray="6 4"
                          dot={{ r: 3 }}
                        />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <ChartCard title="Feature Importances" subtitle="Relative contribution to predictions">
                  <div className="h-[340px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={forecastRun.run.feature_importances} layout="vertical" margin={{ left: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                        <XAxis type="number" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                        <YAxis type="category" dataKey="feature" width={95} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                        <Tooltip
                          contentStyle={{
                            borderRadius: 12,
                            border: "1px solid #334155",
                            backgroundColor: "#0f172a",
                            color: "#f8fafc",
                            fontSize: 12,
                          }}
                        />
                        <Bar dataKey="importance" fill="#6366f1" radius={[0, 6, 6, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
              </div>
            </>
          ) : (
            <div className="surface-card flex flex-col items-center gap-3 py-16 text-center">
              <BrainCircuit className="h-10 w-10 text-brand-500" />
              <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
                No forecast run found yet. Click <strong>Train &amp; Forecast</strong> to fit Ridge vs. XGBoost.
              </p>
            </div>
          )}
        </div>
      )}

      {/* CHURN TAB */}
      {tab === "churn" && (
        <div className="space-y-6">
          <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="text-xs text-slate-600 dark:text-slate-400">
              Leak-free temporal framing: features computed strictly prior to the 90-day observation window.
            </div>
            <button onClick={runChurn} disabled={running === "churn"} className="btn-primary py-2 text-xs">
              {running === "churn" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              Train XGBoost Churn Model
            </button>
          </div>

          {churnRun ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
                {[
                  { label: "ROC-AUC", val: Number(churnRun.run.metrics.roc_auc ?? 0).toFixed(3) },
                  { label: "F1 Score", val: Number(churnRun.run.metrics.f1 ?? 0).toFixed(3) },
                  { label: "Accuracy", val: formatPct(Number(churnRun.run.metrics.accuracy ?? 0) * 100) },
                  { label: "Precision", val: formatPct(Number(churnRun.run.metrics.precision ?? 0) * 100) },
                  { label: "Recall", val: formatPct(Number(churnRun.run.metrics.recall ?? 0) * 100) },
                ].map((m) => (
                  <div key={m.label} className="surface-card p-4">
                    <p className="text-xs font-semibold uppercase text-slate-400">{m.label}</p>
                    <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">{m.val}</p>
                    <p className="text-[11px] text-slate-500">test split (n={churnRun.run.test_rows})</p>
                  </div>
                ))}
              </div>

              <div className="grid gap-6 xl:grid-cols-3">
                <ChartCard title="Feature Importances (XGBoost)" subtitle="Top behavioral churn drivers">
                  <div className="h-[260px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={churnRun.run.feature_importances.slice(0, 8)} layout="vertical" margin={{ left: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                        <XAxis type="number" tick={{ fontSize: 10 }} stroke="#94a3b8" />
                        <YAxis type="category" dataKey="feature" width={120} tick={{ fontSize: 10 }} stroke="#94a3b8" />
                        <Tooltip
                          contentStyle={{
                            borderRadius: 12,
                            border: "1px solid #334155",
                            backgroundColor: "#0f172a",
                            color: "#f8fafc",
                            fontSize: 12,
                          }}
                        />
                        <Bar dataKey="importance" fill="#ec4899" radius={[0, 6, 6, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <ChartCard title="ROC Curve" subtitle={rocPoints.length ? "Held-out test set" : "Run retrain to render curve"}>
                  <div className="h-[260px]">
                    {rocPoints.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={rocPoints}>
                          <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                          <XAxis dataKey="fpr" type="number" domain={[0, 1]} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                          <YAxis dataKey="tpr" type="number" domain={[0, 1]} tick={{ fontSize: 11 }} stroke="#94a3b8" />
                          <Tooltip />
                          <Line type="monotone" dataKey="tpr" name="TPR" stroke="#6366f1" strokeWidth={2.5} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center text-xs text-slate-400">
                        Click Train to view live ROC curve points.
                      </div>
                    )}
                  </div>
                </ChartCard>

                <ChartCard title="Confusion Matrix" subtitle="Test set predictions (threshold = 0.5)">
                  {cm && (
                    <div className="grid h-[260px] grid-cols-2 gap-3 p-2">
                      <div className="flex flex-col items-center justify-center rounded-xl bg-emerald-50 dark:bg-emerald-500/15">
                        <span className="text-2xl font-bold text-emerald-700 dark:text-emerald-300">{cm.tn}</span>
                        <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">True Active (TN)</span>
                      </div>
                      <div className="flex flex-col items-center justify-center rounded-xl bg-amber-50 dark:bg-amber-500/15">
                        <span className="text-2xl font-bold text-amber-700 dark:text-amber-300">{cm.fp}</span>
                        <span className="text-[11px] font-medium text-amber-600 dark:text-amber-400">False Alarm (FP)</span>
                      </div>
                      <div className="flex flex-col items-center justify-center rounded-xl bg-rose-50 dark:bg-rose-500/15">
                        <span className="text-2xl font-bold text-rose-700 dark:text-rose-300">{cm.fn}</span>
                        <span className="text-[11px] font-medium text-rose-600 dark:text-rose-400">Missed Churn (FN)</span>
                      </div>
                      <div className="flex flex-col items-center justify-center rounded-xl bg-brand-50 dark:bg-brand-500/15">
                        <span className="text-2xl font-bold text-brand-700 dark:text-brand-300">{cm.tp}</span>
                        <span className="text-[11px] font-medium text-brand-600 dark:text-brand-400">True Churn (TP)</span>
                      </div>
                    </div>
                  )}
                </ChartCard>
              </div>

              <div className="surface-card overflow-hidden">
                <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Highest Churn Risk Customers
                  </h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-500 dark:bg-slate-800/50 dark:text-slate-400">
                      <tr>
                        <th className="px-5 py-3">Customer</th>
                        <th className="px-5 py-3">Region</th>
                        <th className="px-5 py-3 text-right">Recency</th>
                        <th className="px-5 py-3 text-right">Orders</th>
                        <th className="px-5 py-3 text-right">Spend</th>
                        <th className="px-5 py-3 text-right">Churn Probability</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {churnRun.predictions.slice(0, 12).map((p) => (
                        <tr key={p.id}>
                          <td className="px-5 py-3 font-medium text-slate-900 dark:text-white">
                            {String(p.explanation.customer_name ?? p.entity_id)}{" "}
                            <span className="font-mono text-[10px] text-slate-400">{p.entity_id}</span>
                          </td>
                          <td className="px-5 py-3">{String(p.explanation.region ?? "—")}</td>
                          <td className="px-5 py-3 text-right">{String(p.explanation.recency_days ?? "—")}d</td>
                          <td className="px-5 py-3 text-right">{String(p.explanation.orders_count ?? "—")}</td>
                          <td className="px-5 py-3 text-right">
                            {formatCurrency(Number(p.explanation.total_spend ?? 0))}
                          </td>
                          <td className="px-5 py-3 text-right">
                            <Badge variant={p.explanation.risk_tier === "high" ? "danger" : p.explanation.risk_tier === "medium" ? "warning" : "success"}>
                              {formatPct(Number(p.predicted_value ?? 0) * 100)}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="surface-card py-16 text-center text-sm text-slate-500">
              Click <strong>Train XGBoost Churn Model</strong> to score all customers.
            </div>
          )}
        </div>
      )}

      {/* ANOMALIES TAB */}
      {tab === "anomaly" && (
        <div className="space-y-6">
          <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="flex items-center gap-3">
              <label className="text-xs font-medium text-slate-600 dark:text-slate-400">
                Contamination rate:
              </label>
              <select
                value={contamination}
                onChange={(e) => setContamination(Number(e.target.value))}
                className="input-field w-auto py-2 text-xs"
              >
                <option value={0.01}>1%</option>
                <option value={0.03}>3%</option>
                <option value={0.05}>5%</option>
                <option value={0.1}>10%</option>
              </select>
            </div>
            <button onClick={runAnomaly} disabled={running === "anomaly"} className="btn-primary py-2 text-xs">
              {running === "anomaly" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              Run Isolation Forest
            </button>
          </div>

          {anomalyRun ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Records Analyzed</p>
                  <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                    {Number(anomalyRun.run.metrics.records_analyzed ?? 0).toLocaleString()}
                  </p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Anomalies Flagged</p>
                  <p className="mt-1 text-xl font-bold text-rose-600 dark:text-rose-400">
                    {Number(anomalyRun.run.metrics.anomalies_detected ?? 0)} (
                    {formatPct(Number(anomalyRun.run.metrics.anomaly_rate_pct ?? 0))})
                  </p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Flagged Avg Order</p>
                  <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                    {formatCurrency(Number(anomalyRun.run.metrics.flagged_primary_value_mean ?? 0))}
                  </p>
                </div>
                <div className="surface-card p-4">
                  <p className="text-xs font-semibold uppercase text-slate-400">Normal Avg Order</p>
                  <p className="mt-1 text-xl font-bold text-emerald-600 dark:text-emerald-400">
                    {formatCurrency(Number(anomalyRun.run.metrics.normal_primary_value_mean ?? 0))}
                  </p>
                </div>
              </div>

              <div className="surface-card overflow-hidden">
                <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Most Anomalous Orders (Isolation Forest Score)
                  </h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-500 dark:bg-slate-800/50 dark:text-slate-400">
                      <tr>
                        <th className="px-5 py-3">Order ID</th>
                        <th className="px-5 py-3">Date</th>
                        <th className="px-5 py-3 text-right">Order Value</th>
                        <th className="px-5 py-3 text-right">Score</th>
                        <th className="px-5 py-3">Top Driver (z-score)</th>
                        <th className="px-5 py-3">Matched Flag</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {anomalyRun.predictions.slice(0, 15).map((p) => (
                        <tr key={p.id}>
                          <td className="px-5 py-3 font-mono font-semibold text-slate-900 dark:text-white">
                            {p.entity_id}
                          </td>
                          <td className="px-5 py-3">{formatDate(p.target_date)}</td>
                          <td className="px-5 py-3 text-right font-semibold">
                            {formatCurrency(Number(p.actual_value ?? 0))}
                          </td>
                          <td className="px-5 py-3 text-right font-mono text-rose-600 dark:text-rose-400">
                            {Number(p.predicted_value ?? 0).toFixed(4)}
                          </td>
                          <td className="px-5 py-3">
                            <Badge variant="warning">
                              {String(p.explanation.top_driver)} ({String(p.explanation.top_driver_zscore)}σ)
                            </Badge>
                          </td>
                          <td className="px-5 py-3">
                            {p.explanation.matched_existing_flag ? (
                              <Badge variant="danger">Spike Confirmed</Badge>
                            ) : (
                              <Badge variant="neutral">Statistical</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="surface-card py-16 text-center text-sm text-slate-500">
              Click <strong>Run Isolation Forest</strong> to scan orders for anomalies.
            </div>
          )}
        </div>
      )}

      {/* Recent model run history */}
      {runs.length > 0 && (
        <div className="surface-card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Persisted Model Run History ({runs.length})
            </h3>
          </div>
          <div className="flex flex-wrap gap-2 p-4">
            {runs.slice(0, 8).map((r) => (
              <div
                key={r.id}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] dark:border-slate-800 dark:bg-slate-800/50"
              >
                <span className="font-semibold text-slate-900 dark:text-white">{r.model_type}</span> ·{" "}
                <span className="text-brand-600 dark:text-brand-400">{r.algorithm}</span> ·{" "}
                <span className="text-slate-400">{formatDate(r.created_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

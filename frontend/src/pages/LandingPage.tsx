import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Boxes,
  BrainCircuit,
  Database,
  DollarSign,
  Layers,
  ShieldCheck,
  Terminal,
  Users,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { NeuralFieldCanvas } from "../components/NeuralFieldCanvas";
import { useAuth } from "../context/AuthContext";

const MODULES = [
  {
    code: "01",
    title: "Executive Overview",
    desc: "Period-over-period KPI comparisons, multi-granularity revenue trends, and regional/category attribution computed live via PostgreSQL.",
    icon: Layers,
    spec: "SQL // WINDOW AGGREGATIONS",
  },
  {
    code: "02",
    title: "Sales Analytics",
    desc: "MoM & YoY LAG() growth series, top & lowest performing SKUs, channel mix, and sortable/searchable full order ledger.",
    icon: BarChart3,
    spec: "SQL // LAG() + PAGINATION",
  },
  {
    code: "03",
    title: "Customer Intelligence",
    desc: "NTILE(5) RFM scoring across 9 segments, velocity-based CLV estimation, repeat purchase rates, and M0–M11 cohort retention heatmaps.",
    icon: Users,
    spec: "CTE // NTILE(5) COHORTS",
  },
  {
    code: "04",
    title: "Predictive ML Lab",
    desc: "Chronological holdout forecasting (Ridge vs. XGBoost), leak-free temporal churn classification, and Isolation Forest anomaly detection.",
    icon: BrainCircuit,
    spec: "XGBOOST // SCIKIT-LEARN",
  },
  {
    code: "05",
    title: "Financial Analytics",
    desc: "Gross-to-net P&L waterfall, COGS, operating expenses, gross & net profit margins, and category-level profitability breakdown.",
    icon: DollarSign,
    spec: "LEDGER // P&L RECONCILED",
  },
  {
    code: "06",
    title: "Inventory Intelligence",
    desc: "Stock health tiers, trailing 90-day demand run-rate, annualized turnover ratio, days of supply, and lead-time reorder alerts.",
    icon: Boxes,
    spec: "DEMAND // REORDER ENGINE",
  },
];

const ETL_STAGES = [
  { step: "01", name: "EXTRACT", detail: "CSV / XLSX / XLS with UTF-8 & Latin-1 fallback" },
  { step: "02", name: "DETECT", detail: "Auto-recognizes Generic Retail, Olist & Rossmann schemas" },
  { step: "03", name: "VALIDATE", detail: "Drops bad dates & negative qty; logs every anomaly" },
  { step: "04", name: "TRANSFORM", detail: "Deduplicates, imputes gaps & computes margins" },
  { step: "05", name: "LOAD PG16", detail: "Chunked transactional bulk inserts + audit trail" },
];

const METHODOLOGIES = [
  {
    id: "forecast",
    label: "01 Forecasting",
    title: "Chronological Holdout Time-Series",
    formula: "ŷ(t+h) = f(t, sin(2πm/12), cos(2πm/12), y[t-1..t-k], μ₃)",
    body: "Models never shuffle future dates into training. Both Ridge Regression and XGBoost Regressor are evaluated strictly on the final chronological holdout periods; the winner is selected by lowest test RMSE with widening 90% prediction bands (±1.645·σ·√h).",
    tags: ["NO SHUFFLE", "90% CI BAND", "RIDGE VS XGB"],
  },
  {
    id: "churn",
    label: "02 Churn ML",
    title: "Leak-Free Temporal Framing",
    formula: "X = agg(orders ≤ T − 90d),   y = 𝟙[orders ∈ (T − 90d, T] = ∅]",
    body: "Rather than predicting recency from recency, behavioral features are frozen 90 days before dataset max date and the binary churn label is observed strictly in the subsequent 90-day window. XGBoost is benchmarked transparently against Logistic Regression.",
    tags: ["ZERO LEAKAGE", "STRATIFIED 80/20", "ROC-AUC + F1"],
  },
  {
    id: "anomaly",
    label: "03 Anomalies",
    title: "Standardized Isolation Forest",
    formula: "s(x, n) = 2^(−E[h(x)] / c(n))",
    body: "Standardizes net revenue, cost, discount, profit, item lines, and quantity before fitting 200 isolation trees. Every flagged order records its exact z-score deviation driver so analysts understand why a transaction stood out.",
    tags: ["200 TREES", "Z-SCORE DRIVERS", "ORDER / DAILY"],
  },
  {
    id: "rfm",
    label: "04 RFM",
    title: "PostgreSQL Window Quintiles",
    formula: "Score = (NTILE(5) R, NTILE(5) F, NTILE(5) M) ∈ [1..5]³",
    body: "Computed entirely inside PostgreSQL using CTEs and NTILE(5) window functions across non-cancelled transactions. Segments map directly into Champions, Loyal Customers, At Risk, Cannot Lose Them, and Hibernating.",
    tags: ["PURE SQL", "9 SEGMENTS", "M0–M11 COHORTS"],
  },
];

const STACK = [
  { layer: "DATABASE", tech: "PostgreSQL 16", detail: "Strict mode · UUID · JSONB · ENUM · composite indexes · Alembic" },
  { layer: "BACKEND", tech: "FastAPI + Python 3.10", detail: "Versioned REST /api/v1 · OpenAPI Swagger · Pydantic v2" },
  { layer: "DATA & ETL", tech: "Pandas · NumPy · OpenPyXL", detail: "Multi-schema ingestion · IQR outlier flagging · quality logs" },
  { layer: "ML ENGINE", tech: "Scikit-learn · XGBoost CPU", detail: "Out-of-sample evaluation · persisted ml_model_runs & predictions" },
  { layer: "FRONTEND", tech: "React 18 · TypeScript · Tailwind", detail: "Swiss Neo-Brutalist UI · Recharts · Dark/Light ink toggle" },
  { layer: "SECURITY", tech: "JWT + bcrypt + Docker", detail: "HS256 access/refresh rotation · RBAC · containerized stack" },
];

export function LandingPage() {
  const { user } = useAuth();
  const [activeMethod, setActiveMethod] = useState(METHODOLOGIES[0]);

  return (
    <div className="min-h-screen bg-paper text-ink">
      {/* Sticky Swiss Topbar */}
      <header className="sticky top-0 z-40 border-b-2 border-ink bg-paper-pure/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 lg:px-8">
          <Link to="/" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center border-2 border-ink bg-sci font-mono text-xs font-bold text-white shadow-brutal-sm">
              TQ
            </div>
            <div>
              <p className="font-display text-base font-bold uppercase tracking-tight leading-none text-ink">
                TadbeerIQ
              </p>
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-sci">
                RESEARCH &amp; BI PLATFORM
              </p>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 font-mono text-[11px] font-bold uppercase tracking-wider text-ink-soft md:flex">
            <a href="#modules" className="hover:text-sci">
              01 Modules
            </a>
            <a href="#etl" className="hover:text-sci">
              02 Pipeline
            </a>
            <a href="#methodology" className="hover:text-sci">
              03 Methods
            </a>
            <a href="#stack" className="hover:text-sci">
              04 Stack
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <Link to="/app" className="btn-primary py-2">
                Open Workspace <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary hidden py-2 sm:inline-flex">
                  Sign In
                </Link>
                <Link to="/login" className="btn-primary py-2">
                  Launch Platform <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* HERO — Interactive Neural Particle Field */}
      <section className="relative flex min-h-[calc(100vh-4rem)] flex-col justify-between overflow-hidden border-b-2 border-ink bg-paper">
        <div className="absolute inset-0">
          <NeuralFieldCanvas />
        </div>

        {/* Floating Top Index Strip */}
        <div className="pointer-events-none relative z-10 mx-auto flex w-full max-w-[1440px] flex-wrap items-center justify-between gap-2 px-4 pt-6 lg:px-8">
          <span className="border-2 border-ink bg-paper-pure px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-widest text-ink shadow-brutal-sm">
            ISSUE 01 // ENTERPRISE ANALYTICS &amp; PREDICTIVE ML
          </span>
          <span className="border-2 border-ink bg-ink px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-widest text-paper">
            STRICT POSTGRESQL 16 · ZERO FABRICATED METRICS
          </span>
        </div>

        {/* Center / Bottom Hero Content */}
        <div className="pointer-events-none relative z-10 mx-auto w-full max-w-[1440px] px-4 py-12 lg:px-8 lg:py-16">
          <div className="pointer-events-auto max-w-2xl border-2 border-ink bg-paper-pure p-6 shadow-brutal-lg sm:p-10">
            <p className="swiss-index mb-3">[00 // TADBEERIQ PLATFORM]</p>
            <h1 className="font-display text-4xl font-bold leading-[1.03] tracking-tight text-ink sm:text-6xl">
              Intelligence is an{" "}
              <span className="inline-block bg-sci px-2 text-white">evolving</span>{" "}
              structure.
            </h1>
            <p className="mt-5 max-w-xl font-mono text-xs leading-relaxed text-ink-soft sm:text-sm">
              End-to-end enterprise data engineering, SQL-verified business intelligence, and
              honest out-of-sample machine learning. Hover to repel the field, click to send a
              propagation wave, or enter the live workspace.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link to={user ? "/app" : "/login"} className="btn-primary px-6 py-3">
                {user ? "Go to Dashboard" : "Launch Workspace"} <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#modules" className="btn-secondary px-5 py-3">
                Explore Architecture <ArrowUpRight className="h-4 w-4" />
              </a>
            </div>
          </div>
        </div>

        {/* Bottom Specification Ribbon */}
        <div className="relative z-10 border-t-2 border-ink bg-paper-pure">
          <div className="mx-auto grid max-w-[1440px] grid-cols-2 divide-x-2 divide-y-2 divide-ink font-mono text-[11px] sm:grid-cols-4 sm:divide-y-0">
            {[
              { k: "DB TABLES", v: "14 PG16 ENTITIES" },
              { k: "ML MODELS", v: "RIDGE · XGB · IFOREST" },
              { k: "ETL SCHEMAS", v: "RETAIL · OLIST · ROSSMANN" },
              { k: "AUTH SPEC", v: "HS256 JWT + BCRYPT" },
            ].map((item) => (
              <div key={item.k} className="px-4 py-3 lg:px-8">
                <p className="text-[9px] font-bold uppercase tracking-[0.18em] text-sci">
                  {item.k}
                </p>
                <p className="mt-0.5 font-bold text-ink">{item.v}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 01 // MODULES */}
      <section id="modules" className="mx-auto max-w-[1440px] px-4 py-16 lg:px-8 lg:py-24">
        <div className="mb-10 flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink pb-6">
          <div>
            <p className="swiss-index">[01 // CORE MODULES]</p>
            <h2 className="mt-2 font-display text-3xl font-bold uppercase tracking-tight text-ink sm:text-4xl">
              Built for Analysts, Scientists &amp; Engineers
            </h2>
          </div>
          <p className="max-w-sm font-mono text-xs text-ink-muted">
            Every KPI and chart is queried directly from PostgreSQL — never hardcoded.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {MODULES.map((m) => {
            const Icon = m.icon;
            return (
              <div key={m.code} className="surface-card-interactive flex flex-col justify-between p-6">
                <div>
                  <div className="flex items-start justify-between">
                    <span className="font-mono text-xs font-bold text-sci">[{m.code}]</span>
                    <div className="border-2 border-ink bg-paper p-2">
                      <Icon className="h-4 w-4 text-ink" />
                    </div>
                  </div>
                  <h3 className="mt-4 font-display text-xl font-bold uppercase tracking-tight text-ink">
                    {m.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-ink-soft">{m.desc}</p>
                </div>
                <div className="mt-6 border-t-2 border-hairline pt-3 font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted">
                  {m.spec}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 02 // ETL PIPELINE */}
      <section id="etl" className="border-y-2 border-ink bg-ink text-paper">
        <div className="mx-auto max-w-[1440px] px-4 py-16 lg:px-8 lg:py-20">
          <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-sci-dark">
                [02 // DATA ENGINEERING]
              </p>
              <h2 className="mt-2 font-display text-3xl font-bold uppercase tracking-tight sm:text-4xl">
                Five-Stage Verified ETL Pipeline
              </h2>
            </div>
            <span className="border-2 border-paper px-3 py-1 font-mono text-[10px] font-bold uppercase">
              FULL DATA QUALITY AUDIT TRAIL
            </span>
          </div>

          <div className="grid gap-4 md:grid-cols-5">
            {ETL_STAGES.map((stage) => (
              <div
                key={stage.step}
                className="flex flex-col justify-between border-2 border-paper/80 bg-ink-900 p-5 transition hover:border-sci-dark"
              >
                <div>
                  <span className="inline-block bg-sci-dark px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                    {stage.step}
                  </span>
                  <h3 className="mt-3 font-display text-lg font-bold tracking-tight text-white">
                    {stage.name}
                  </h3>
                </div>
                <p className="mt-4 font-mono text-[11px] leading-relaxed text-slate-300">
                  {stage.detail}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 03 // INTERACTIVE METHODOLOGY EXPLORER */}
      <section id="methodology" className="mx-auto max-w-[1440px] px-4 py-16 lg:px-8 lg:py-24">
        <div className="mb-10 border-b-2 border-ink pb-6">
          <p className="swiss-index">[03 // SCIENTIFIC METHODOLOGY]</p>
          <h2 className="mt-2 font-display text-3xl font-bold uppercase tracking-tight text-ink sm:text-4xl">
            Honest Math. Zero Fake Accuracy.
          </h2>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          <div className="flex flex-col gap-2 lg:col-span-4">
            {METHODOLOGIES.map((m) => (
              <button
                key={m.id}
                onClick={() => setActiveMethod(m)}
                className={`border-2 border-ink px-4 py-3.5 text-left font-mono text-xs font-bold uppercase tracking-wider transition ${
                  activeMethod.id === m.id
                    ? "bg-sci text-white shadow-brutal-sm"
                    : "bg-paper-pure text-ink hover:bg-paper-dim"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="surface-card flex flex-col justify-between p-6 sm:p-8 lg:col-span-8">
            <div>
              <span className="swiss-index">[SPECIFICATION // {activeMethod.label}]</span>
              <h3 className="mt-2 font-display text-2xl font-bold uppercase tracking-tight text-ink">
                {activeMethod.title}
              </h3>

              <div className="mt-5 overflow-x-auto border-2 border-ink bg-ink px-4 py-3 font-mono text-xs text-paper sm:text-sm">
                <span className="mr-2 text-sci-dark">&gt;</span>
                {activeMethod.formula}
              </div>

              <p className="mt-5 text-sm leading-relaxed text-ink-soft">{activeMethod.body}</p>
            </div>

            <div className="mt-6 flex flex-wrap gap-2">
              {activeMethod.tags.map((tag) => (
                <span
                  key={tag}
                  className="border border-ink bg-paper-dim px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-wider text-ink"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 04 // TECHNOLOGY STACK INDEX */}
      <section id="stack" className="border-t-2 border-ink bg-paper-pure">
        <div className="mx-auto max-w-[1440px] px-4 py-16 lg:px-8">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="swiss-index">[04 // SYSTEM ARCHITECTURE]</p>
              <h2 className="mt-2 font-display text-3xl font-bold uppercase tracking-tight text-ink">
                Production Technology Index
              </h2>
            </div>
            <div className="flex items-center gap-2 font-mono text-[11px] font-bold text-ink-soft">
              <Terminal className="h-4 w-4 text-sci" />
              DOCKER COMPOSE READY
            </div>
          </div>

          <div className="border-2 border-ink">
            {STACK.map((row, idx) => (
              <div
                key={row.layer}
                className={`grid gap-2 px-5 py-4 sm:grid-cols-12 sm:items-center ${
                  idx > 0 ? "border-t-2 border-ink" : ""
                } transition hover:bg-sci-soft/50`}
              >
                <div className="font-mono text-[11px] font-bold uppercase tracking-widest text-sci sm:col-span-3">
                  {row.layer}
                </div>
                <div className="font-display text-base font-bold text-ink sm:col-span-4">
                  {row.tech}
                </div>
                <div className="font-mono text-xs text-ink-soft sm:col-span-5">{row.detail}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FINAL CTA & FOOTER */}
      <footer className="border-t-2 border-ink bg-sci text-white">
        <div className="mx-auto flex max-w-[1440px] flex-col items-start justify-between gap-6 px-4 py-14 sm:flex-row sm:items-center lg:px-8">
          <div>
            <p className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-white/80">
              [READY // ENTER WORKSPACE]
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold tracking-tight sm:text-4xl">
              Inspect live data &amp; models now.
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link
              to={user ? "/app" : "/login"}
              className="inline-flex items-center gap-2 border-2 border-ink bg-paper-pure px-6 py-3 font-mono text-xs font-bold uppercase tracking-wider text-ink shadow-brutal transition hover:-translate-x-0.5 hover:-translate-y-0.5"
            >
              {user ? "Open Dashboard" : "Sign In / Register"} <ArrowRight className="h-4 w-4" />
            </Link>
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 border-2 border-white px-5 py-3 font-mono text-xs font-bold uppercase tracking-wider text-white transition hover:bg-white hover:text-sci"
            >
              <Database className="h-4 w-4" /> API Docs
            </a>
          </div>
        </div>
        <div className="border-t-2 border-ink bg-ink px-4 py-4 font-mono text-[10px] uppercase tracking-widest text-slate-400 lg:px-8">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2">
            <span>© 2026 TADBEERIQ PLATFORM · SWISS NEO-BRUTALIST EDITION</span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-sci-dark" />
              DEMO DATA CLEARLY DISTINGUISHED FROM REAL UPLOADS
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

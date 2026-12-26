import { Activity, ArrowRight, BarChart3, BrainCircuit, Database, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { extractApiError } from "../lib/api";

export function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(fullName.trim(), email.trim(), password);
      }
      navigate("/", { replace: true });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const features = [
    { icon: Database, title: "Automated ETL Pipelines", desc: "CSV/Excel ingestion into PostgreSQL 16 with quality logs." },
    { icon: BarChart3, title: "SQL-Driven Analytics", desc: "Executive KPIs, RFM cohorts, P&L margins, and inventory." },
    { icon: BrainCircuit, title: "Transparent ML Models", desc: "Forecasting, XGBoost churn, and Isolation Forest anomalies." },
    { icon: ShieldCheck, title: "Enterprise Security", desc: "JWT auth, bcrypt password hashing, and role-based access." },
  ];

  return (
    <div className="grid min-h-screen lg:grid-cols-12">
      {/* Left branding hero */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-slate-950 p-12 text-white lg:col-span-6 lg:flex">
        <div className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-brand-600/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -right-24 h-[28rem] w-[28rem] rounded-full bg-indigo-500/20 blur-3xl" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-indigo-600 shadow-lg">
            <Activity className="h-6 w-6 text-white" />
          </div>
          <div>
            <p className="text-xl font-bold tracking-tight">AnalytIQ</p>
            <p className="text-xs font-medium uppercase tracking-widest text-brand-300">
              Enterprise Intelligence
            </p>
          </div>
        </div>

        <div className="relative z-10 my-12 space-y-6">
          <h1 className="max-w-lg text-4xl font-extrabold leading-tight tracking-tight">
            Turn raw business datasets into{" "}
            <span className="bg-gradient-to-r from-brand-400 to-sky-400 bg-clip-text text-transparent">
              verified decisions
            </span>
          </h1>
          <p className="max-w-md text-sm leading-relaxed text-slate-400">
            End-to-end data engineering, PostgreSQL analytics, and honest out-of-sample machine
            learning — built in one unified platform.
          </p>

          <div className="grid grid-cols-2 gap-4 pt-4">
            {features.map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur-sm"
                >
                  <Icon className="mb-2 h-5 w-5 text-brand-400" />
                  <p className="text-xs font-semibold text-white">{f.title}</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{f.desc}</p>
                </div>
              );
            })}
          </div>
        </div>

        <p className="relative z-10 text-xs text-slate-500">
          AnalytIQ Platform · PostgreSQL 16 + FastAPI + React + XGBoost
        </p>
      </div>

      {/* Right form */}
      <div className="flex items-center justify-center bg-slate-50 p-6 lg:col-span-6 dark:bg-slate-950">
        <div className="surface-card w-full max-w-md p-8">
          <div className="mb-6 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
              <Activity className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold text-slate-900 dark:text-white">AnalytIQ</span>
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {mode === "login"
              ? "Sign in to access your analytics workspace."
              : "Register an analyst account to upload datasets and run models."}
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {mode === "register" && (
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="input-field"
                />
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Work Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@analytiq.io"
                className="input-field"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Password
              </label>
              <input
                type="password"
                required
                minLength={mode === "register" ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="input-field"
              />
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900/50 dark:bg-rose-500/10 dark:text-rose-300">
                {error}
              </div>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting
                ? mode === "login"
                  ? "Signing in..."
                  : "Creating account..."
                : mode === "login"
                  ? "Sign In"
                  : "Create Account"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {mode === "login" && (
            <div className="mt-4 rounded-xl bg-slate-100 px-3.5 py-2.5 text-xs text-slate-600 dark:bg-slate-800/70 dark:text-slate-400">
              <span className="font-semibold text-slate-800 dark:text-slate-200">
                Dev admin account:
              </span>{" "}
              <code className="font-mono">admin@analytiq.io</code> /{" "}
              <code className="font-mono">AnalytIQ!2026</code>
            </div>
          )}

          <p className="mt-6 text-center text-xs text-slate-500 dark:text-slate-400">
            {mode === "login" ? "Don't have an account? " : "Already have an account? "}
            <button
              type="button"
              onClick={() => {
                setMode(mode === "login" ? "register" : "login");
                setError(null);
              }}
              className="font-semibold text-brand-600 hover:underline dark:text-brand-400"
            >
              {mode === "login" ? "Register" : "Sign in"}
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}

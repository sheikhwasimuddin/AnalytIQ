import { ArrowLeft, ArrowRight } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { NeuralFieldCanvas } from "../components/NeuralFieldCanvas";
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
      navigate("/app", { replace: true });
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-paper lg:grid-cols-12">
      {/* Left interactive Swiss scientific canvas */}
      <div className="relative hidden flex-col justify-between overflow-hidden border-r-2 border-ink bg-paper lg:col-span-7 lg:flex">
        <div className="absolute inset-0">
          <NeuralFieldCanvas />
        </div>

        {/* Top scientific index header */}
        <div className="pointer-events-none relative z-10 flex items-center justify-between border-b-2 border-ink bg-paper/85 px-8 py-4 backdrop-blur-sm">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center border-2 border-ink bg-sci font-mono text-xs font-bold text-white shadow-brutal-sm">
              AQ
            </div>
            <div>
              <p className="font-display text-lg font-bold uppercase tracking-tight text-ink">
                AnalytIQ
              </p>
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-sci">
                INTELLIGENCE &amp; PREDICTIVE LAB
              </p>
            </div>
          </div>
          <span className="border-2 border-ink bg-paper-pure px-2.5 py-1 font-mono text-[10px] font-bold uppercase text-ink">
            SYS // PG16 + XGBOOST
          </span>
        </div>

        {/* Bottom editorial headline */}
        <div className="pointer-events-none relative z-10 p-10 pb-14">
          <div className="inline-block border-2 border-ink bg-paper-pure px-6 py-5 shadow-brutal-lg">
            <p className="swiss-index mb-2">[00 // COMPUTATIONAL BI]</p>
            <h1 className="max-w-lg font-display text-4xl font-bold leading-[1.06] tracking-tight text-ink">
              Intelligence is an{" "}
              <span className="bg-sci px-1.5 text-white">evolving</span> structure.
            </h1>
            <p className="mt-3 max-w-md font-mono text-xs leading-relaxed text-ink-soft">
              SQL-verified analytics, leak-free ML evaluation, and automated ETL pipelines on
              strict PostgreSQL 16.
            </p>
          </div>
        </div>
      </div>

      {/* Right Neo-Brutalist auth panel */}
      <div className="flex items-center justify-center p-6 lg:col-span-5">
        <div className="surface-card w-full max-w-md p-8">
          <Link
            to="/"
            className="mb-4 inline-flex items-center gap-1.5 font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted hover:text-sci"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Home
          </Link>
          <div className="mb-6 flex items-center justify-between border-b-2 border-ink pb-4 dark:border-slate-700">
            <div>
              <span className="swiss-index">[ACCESS // JWT]</span>
              <h2 className="mt-1 font-display text-2xl font-bold uppercase tracking-tight text-ink dark:text-paper">
                {mode === "login" ? "Sign In" : "Register"}
              </h2>
            </div>
            <div className="flex h-10 w-10 items-center justify-center border-2 border-ink bg-sci font-mono text-xs font-bold text-white lg:hidden">
              AQ
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-soft dark:text-slate-300">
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
              <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-soft dark:text-slate-300">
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
              <label className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-widest text-ink-soft dark:text-slate-300">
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
              <div className="border-2 border-ink bg-rose-500 px-3.5 py-2.5 font-mono text-xs font-bold text-white">
                {error}
              </div>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting
                ? mode === "login"
                  ? "AUTHENTICATING..."
                  : "CREATING ACCOUNT..."
                : mode === "login"
                  ? "Enter Workspace"
                  : "Create Account"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {mode === "login" && (
            <div className="mt-5 border-2 border-ink bg-paper p-3 font-mono text-[11px] text-ink-soft dark:border-slate-700 dark:bg-ink-800 dark:text-slate-300">
              <p className="font-bold uppercase tracking-wider text-ink dark:text-paper">
                DEV ADMIN CREDENTIALS
              </p>
              <p className="mt-1">
                admin@analytiq.io / <span className="text-sci dark:text-sci-dark">AnalytIQ!2026</span>
              </p>
            </div>
          )}

          <p className="mt-6 text-center font-mono text-xs text-ink-muted dark:text-slate-400">
            {mode === "login" ? "No account? " : "Have an account? "}
            <button
              type="button"
              onClick={() => {
                setMode(mode === "login" ? "register" : "login");
                setError(null);
              }}
              className="font-bold uppercase text-sci underline decoration-2 underline-offset-4 hover:text-ink dark:text-sci-dark"
            >
              {mode === "login" ? "Register" : "Sign in"}
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}

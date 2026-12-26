import { Code2, Loader2, Send, Sparkles, Terminal } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge } from "../components/Badge";
import { EmptyDatasetState, ErrorState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";

interface AssistantAnswer {
  question: string;
  intent: string;
  answer: string;
  sql_executed: string;
  columns: string[];
  rows: Record<string, unknown>[];
  data_source_note: string;
  dataset_is_demo: boolean;
  llm_enhanced?: boolean;
  llm_model?: string | null;
  llm_error?: string | null;
  suggestions: string[];
}

function renderBold(text: string) {
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, idx) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={idx} className="font-bold text-ink dark:text-white">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

export function AssistantPage() {
  const { activeDataset } = useDataset();
  const [question, setQuestion] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [history, setHistory] = useState<AssistantAnswer[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSql, setShowSql] = useState<Record<number, boolean>>({});

  useEffect(() => {
    if (!activeDataset) return;
    api
      .get<{ suggestions: string[] }>(`/assistant/${activeDataset.id}/suggestions`)
      .then((res) => setSuggestions(res.data.suggestions))
      .catch(() => setSuggestions([]));
  }, [activeDataset]);

  if (!activeDataset) return <EmptyDatasetState />;

  const ask = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setQuestion("");
    try {
      const { data } = await api.post<AssistantAnswer>(
        `/assistant/${activeDataset.id}/ask`,
        { question: trimmed }
      );
      setHistory((prev) => [data, ...prev]);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    ask(question);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink pb-4 dark:border-slate-700">
        <div>
          <span className="swiss-index">[08 // VERIFIED SQL Q&amp;A]</span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-tight text-ink dark:text-paper">
            Natural Language Analytics Assistant
          </h1>
          <p className="mt-1 font-mono text-xs text-ink-muted dark:text-slate-400">
            Every answer is executed directly against PostgreSQL 16 — zero hallucinated figures.
          </p>
        </div>
        <Badge variant={activeDataset.is_demo ? "demo" : "success"}>
          {activeDataset.is_demo ? "DEMO DATA" : "REAL UPLOAD"}
        </Badge>
      </div>

      {/* Prompt bar */}
      <form onSubmit={handleSubmit} className="surface-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Terminal className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-sci" />
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask e.g. Which region generated the highest revenue?"
              className="input-field py-3 pl-10 text-sm"
            />
          </div>
          <button type="submit" disabled={loading || !question.trim()} className="btn-primary px-6 py-3">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            Run Query
          </button>
        </div>

        {suggestions.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => ask(s)}
                disabled={loading}
                className="border-2 border-ink bg-paper px-2.5 py-1.5 font-mono text-[11px] font-medium text-ink transition hover:-translate-x-0.5 hover:-translate-y-0.5 hover:border-sci hover:bg-sci hover:text-white hover:shadow-brutal-sm dark:border-slate-700 dark:bg-ink-800 dark:text-slate-200 dark:hover:bg-sci-dark"
              >
                {s}
              </button>
            ))}
          </div>
        )}
      </form>

      {error && <ErrorState message={error} />}

      {/* Responses */}
      {history.length === 0 ? (
        <div className="surface-card flex flex-col items-center justify-center gap-3 py-16 text-center">
          <div className="border-2 border-ink bg-sci p-3 text-white shadow-brutal-sm">
            <Sparkles className="h-7 w-7" />
          </div>
          <h2 className="font-display text-lg font-bold uppercase text-ink dark:text-paper">
            Ready to query PostgreSQL
          </h2>
          <p className="max-w-md font-mono text-xs text-ink-muted dark:text-slate-400">
            Click any suggested prompt above or type a business question about revenue, products,
            regions, churn risk, anomalies, or inventory stock.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {history.map((item, idx) => (
            <div key={`${item.intent}-${idx}`} className="surface-card overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b-2 border-ink bg-paper px-5 py-3 dark:border-slate-700 dark:bg-ink-800">
                <p className="font-display text-sm font-bold text-ink dark:text-paper">
                  &ldquo;{item.question}&rdquo;
                </p>
                <div className="flex items-center gap-2">
                  <Badge variant="brand">{item.intent}</Badge>
                  <Badge variant={item.llm_enhanced ? "success" : "neutral"}>
                    {item.llm_enhanced ? `SQL + ${item.llm_model ?? "OPENAI"}` : "VERIFIED SQL"}
                  </Badge>
                  <button
                    type="button"
                    onClick={() => setShowSql((s) => ({ ...s, [idx]: !s[idx] }))}
                    className="inline-flex items-center gap-1 border border-ink bg-paper-pure px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-ink hover:bg-ink hover:text-white dark:border-slate-600 dark:bg-ink-900 dark:text-paper"
                  >
                    <Code2 className="h-3 w-3" /> {showSql[idx] ? "Hide SQL" : "Inspect SQL"}
                  </button>
                </div>
              </div>

              <div className="space-y-4 p-5">
                <p className="text-sm leading-relaxed text-ink-soft dark:text-slate-200">
                  {renderBold(item.answer)}
                </p>

                {item.llm_error && (
                  <div className="border-2 border-ink bg-amber-300 px-3 py-2 font-mono text-[11px] font-bold text-ink">
                    FALLBACK TO VERIFIED SQL — {item.llm_error}
                  </div>
                )}

                {showSql[idx] && (
                  <pre className="overflow-x-auto border-2 border-ink bg-ink p-4 font-mono text-[11px] leading-relaxed text-emerald-300">
                    {item.sql_executed}
                  </pre>
                )}

                {item.rows.length > 0 && (
                  <div className="overflow-x-auto border-2 border-ink dark:border-slate-700">
                    <table className="w-full text-left font-mono text-xs">
                      <thead className="bg-ink text-[10px] font-bold uppercase tracking-wider text-paper dark:bg-ink-950">
                        <tr>
                          {item.columns.map((col) => (
                            <th key={col} className="whitespace-nowrap px-4 py-2.5">
                              {col.replace(/_/g, " ")}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-hairline dark:divide-slate-800">
                        {item.rows.map((r, rIdx) => (
                          <tr key={rIdx} className="tabular hover:bg-sci-soft/50 dark:hover:bg-sci/15">
                            {item.columns.map((col) => (
                              <td key={col} className="whitespace-nowrap px-4 py-2 text-ink-soft dark:text-slate-200">
                                {String(r[col] ?? "—")}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <p className="font-mono text-[10px] uppercase tracking-wider text-ink-muted">
                  SOURCE: {item.data_source_note}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

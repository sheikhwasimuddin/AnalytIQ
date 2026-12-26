import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { cn } from "../lib/format";

export interface ColumnDef<T> {
  key: string;
  header: string;
  sortable?: boolean;
  align?: "left" | "right" | "center";
  render: (row: T) => React.ReactNode;
}

interface DataTableProps<T> {
  columns: ColumnDef<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  loading?: boolean;
  emptyMessage?: string;
  page?: number;
  totalPages?: number;
  totalItems?: number;
  onPageChange?: (page: number) => void;
  sortBy?: string;
  sortDir?: "asc" | "desc";
  onSort?: (key: string) => void;
  search?: string;
  onSearchChange?: (val: string) => void;
  searchPlaceholder?: string;
  toolbarExtra?: React.ReactNode;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  loading = false,
  emptyMessage = "No matching records found.",
  page = 1,
  totalPages = 1,
  totalItems,
  onPageChange,
  sortBy,
  sortDir,
  onSort,
  search,
  onSearchChange,
  searchPlaceholder = "SEARCH...",
  toolbarExtra,
}: DataTableProps<T>) {
  const showToolbar = onSearchChange !== undefined || toolbarExtra !== undefined;

  return (
    <div className="surface-card overflow-hidden">
      {showToolbar && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-ink bg-paper px-4 py-3 dark:border-slate-700 dark:bg-ink-800/70">
          {onSearchChange !== undefined ? (
            <div className="relative w-full max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted" />
              <input
                type="text"
                value={search ?? ""}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={searchPlaceholder}
                className="input-field py-1.5 pl-9"
              />
            </div>
          ) : (
            <div />
          )}
          {toolbarExtra && <div className="flex flex-wrap items-center gap-2">{toolbarExtra}</div>}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b-2 border-ink bg-ink font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-paper dark:border-slate-700 dark:bg-ink-950">
              {columns.map((col) => {
                const isSorted = sortBy === col.key;
                return (
                  <th
                    key={col.key}
                    onClick={col.sortable && onSort ? () => onSort(col.key) : undefined}
                    className={cn(
                      "whitespace-nowrap px-4 py-3",
                      col.align === "right" && "text-right",
                      col.align === "center" && "text-center",
                      col.sortable && onSort && "cursor-pointer select-none hover:bg-sci hover:text-white"
                    )}
                  >
                    <span
                      className={cn(
                        "inline-flex items-center gap-1",
                        col.align === "right" && "flex-row-reverse"
                      )}
                    >
                      {col.header}
                      {col.sortable && isSorted && (sortDir === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                    </span>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline font-mono dark:divide-slate-800">
            {loading ? (
              <tr>
                <td colSpan={columns.length} className="px-4 py-10 text-center text-ink-muted">
                  QUERYING POSTGRESQL...
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-4 py-10 text-center text-ink-muted">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr
                  key={rowKey(row)}
                  className="tabular transition-colors hover:bg-sci-soft/60 dark:hover:bg-sci/15"
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={cn(
                        "whitespace-nowrap px-4 py-2.5 text-ink-soft dark:text-slate-200",
                        col.align === "right" && "text-right",
                        col.align === "center" && "text-center"
                      )}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {onPageChange && totalPages > 1 && (
        <div className="flex items-center justify-between border-t-2 border-ink bg-paper px-4 py-2.5 font-mono text-[11px] text-ink-muted dark:border-slate-700 dark:bg-ink-800/70 dark:text-slate-400">
          <span>
            PG <strong className="text-ink dark:text-paper">{page}</strong> /{" "}
            <strong className="text-ink dark:text-paper">{totalPages}</strong>
            {totalItems !== undefined && ` · ${totalItems.toLocaleString()} ROWS`}
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="btn-secondary px-2.5 py-1 text-[10px]"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> PREV
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="btn-secondary px-2.5 py-1 text-[10px]"
            >
              NEXT <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

import { AlertTriangle, Boxes, PackageCheck, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge } from "../components/Badge";
import { ChartCard } from "../components/ChartCard";
import { DataTable, type ColumnDef } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { EmptyDatasetState, ErrorState, LoadingState } from "../components/States";
import { useDataset } from "../context/DatasetContext";
import { api, extractApiError } from "../lib/api";
import { formatCurrency, formatNumber } from "../lib/format";
import type { InventoryProductRow, InventorySummary, PaginatedResponse } from "../types/api";

export function InventoryAnalyticsPage() {
  const { activeDataset } = useDataset();
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [products, setProducts] = useState<PaginatedResponse<InventoryProductRow> | null>(null);
  const [loading, setLoading] = useState(false);
  const [tableLoading, setTableLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("stock_quantity");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");

  const loadSummary = useCallback(async () => {
    if (!activeDataset) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<InventorySummary>(`/analytics/${activeDataset.id}/inventory/summary`);
      setSummary(res.data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [activeDataset]);

  const loadProducts = useCallback(async () => {
    if (!activeDataset) return;
    setTableLoading(true);
    try {
      const params: Record<string, string | number> = {
        page,
        page_size: 10,
        sort_by: sortBy,
        sort_dir: sortDir,
      };
      if (statusFilter) params.stock_status = statusFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get<PaginatedResponse<InventoryProductRow>>(
        `/analytics/${activeDataset.id}/inventory/products`,
        { params }
      );
      setProducts(res.data);
    } finally {
      setTableLoading(false);
    }
  }, [activeDataset, page, sortBy, sortDir, statusFilter, search]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    const t = setTimeout(loadProducts, 200);
    return () => clearTimeout(t);
  }, [loadProducts]);

  if (!activeDataset) return <EmptyDatasetState />;

  const handleSort = (key: string) => {
    if (sortBy === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortBy(key);
      setSortDir("asc");
    }
  };

  const columns: ColumnDef<InventoryProductRow>[] = [
    {
      key: "product_name",
      header: "Product / SKU",
      render: (r) => (
        <div>
          <p className="font-semibold text-slate-900 dark:text-white">{r.product_name}</p>
          <p className="font-mono text-[10px] text-slate-400">{r.sku || r.external_product_id}</p>
        </div>
      ),
    },
    { key: "category", header: "Category", render: (r) => r.category },
    {
      key: "stock_status",
      header: "Status",
      render: (r) => (
        <Badge
          variant={
            r.stock_status === "out_of_stock"
              ? "danger"
              : r.stock_status === "low_stock"
                ? "warning"
                : r.stock_status === "overstock"
                  ? "brand"
                  : "success"
          }
        >
          {r.stock_status.replace(/_/g, " ")}
        </Badge>
      ),
    },
    { key: "stock_quantity", header: "On Hand", sortable: true, align: "right", render: (r) => `${r.stock_quantity} / ${r.reorder_level}` },
    { key: "units_sold_90d", header: "90d Demand", sortable: true, align: "right", render: (r) => r.units_sold_90d },
    {
      key: "days_of_supply",
      header: "Days Supply",
      sortable: true,
      align: "right",
      render: (r) => (r.days_of_supply !== null ? `${r.days_of_supply.toFixed(0)}d` : "—"),
    },
    {
      key: "inventory_turnover_annualized",
      header: "Turnover",
      sortable: true,
      align: "right",
      render: (r) => `${r.inventory_turnover_annualized.toFixed(2)}x`,
    },
    {
      key: "recommended_reorder_qty",
      header: "Reorder Qty",
      sortable: true,
      align: "right",
      render: (r) =>
        r.recommended_reorder_qty > 0 ? (
          <span className="font-bold text-amber-600 dark:text-amber-400">+{r.recommended_reorder_qty}</span>
        ) : (
          "—"
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Inventory Intelligence
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Stock health, annualized turnover, low-stock alerts, and demand-based reorder recommendations
        </p>
      </div>

      {loading && !summary ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadSummary} />
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard title="Inventory Value" value={formatCurrency(summary.total_inventory_value, true)} subtitle={`${formatNumber(summary.total_units_on_hand)} units across ${summary.total_skus} SKUs`} icon={Boxes} accent="brand" />
            <KpiCard title="Low Stock Alerts" value={formatNumber(summary.low_stock_count + summary.out_of_stock_count)} subtitle={`${summary.out_of_stock_count} out of stock`} icon={AlertTriangle} accent="rose" />
            <KpiCard title="Healthy SKUs" value={formatNumber(summary.healthy_stock_count)} subtitle={`${summary.overstock_count} overstock (>180d)`} icon={PackageCheck} accent="emerald" />
            <KpiCard title="Avg Turnover" value={`${summary.avg_turnover_annualized.toFixed(2)}x`} subtitle="annualized run-rate" icon={RefreshCw} accent="sky" />
          </div>

          <ChartCard title="Stock Value by Category" subtitle="Total cost value on hand per category">
            <div className="h-[290px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.category_inventory}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                  <XAxis dataKey="category" tick={{ fontSize: 11 }} stroke="#94a3b8" />
                  <YAxis tickFormatter={(v) => formatCurrency(v, true)} tick={{ fontSize: 11 }} stroke="#94a3b8" width={68} />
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
                  <Bar dataKey="stock_value" name="Stock Value" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <DataTable
            columns={columns}
            rows={products?.items ?? []}
            rowKey={(r) => r.product_id}
            loading={tableLoading}
            page={products?.page ?? 1}
            totalPages={products?.total_pages ?? 1}
            totalItems={products?.total}
            onPageChange={setPage}
            sortBy={sortBy}
            sortDir={sortDir}
            onSort={handleSort}
            search={search}
            onSearchChange={(val) => {
              setSearch(val);
              setPage(1);
            }}
            searchPlaceholder="Search SKU or product..."
            toolbarExtra={
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="input-field w-auto py-2 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="out_of_stock">Out of Stock</option>
                <option value="low_stock">Low Stock</option>
                <option value="healthy">Healthy</option>
                <option value="overstock">Overstock</option>
              </select>
            }
          />
        </>
      ) : null}
    </div>
  );
}

import {
  BarChart3,
  Boxes,
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  Database,
  DollarSign,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useDataset } from "../context/DatasetContext";
import { useTheme } from "../context/ThemeContext";
import { cn } from "../lib/format";
import { Badge } from "./Badge";

const NAV_GROUPS = [
  {
    label: "01 // ANALYTICS",
    items: [
      { to: "/app", code: "01", label: "Overview", icon: LayoutDashboard, end: true },
      { to: "/app/sales", code: "02", label: "Sales Analytics", icon: BarChart3 },
      { to: "/app/customers", code: "03", label: "Customer Intel", icon: Users },
      { to: "/app/predictive", code: "04", label: "Predictive ML", icon: BrainCircuit },
      { to: "/app/financial", code: "05", label: "Financials", icon: DollarSign },
      { to: "/app/inventory", code: "06", label: "Inventory", icon: Boxes },
    ],
  },
  {
    label: "02 // PLATFORM",
    items: [
      { to: "/app/etl", code: "07", label: "Data & ETL", icon: Database },
      { to: "/app/assistant", code: "08", label: "NL Assistant", icon: Sparkles },
      { to: "/app/reports", code: "09", label: "Reports", icon: FileText },
      { to: "/app/settings", code: "10", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { datasets, activeDataset, setActiveDatasetId } = useDataset();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col bg-paper-pure dark:bg-ink-900">
      {/* Brand header */}
      <div className="flex h-16 items-center justify-between border-b-2 border-ink px-4 dark:border-slate-700">
        <Link to="/" title="Back to TadbeerIQ Homepage" className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center border-2 border-ink bg-sci font-mono text-sm font-bold text-white shadow-brutal-sm dark:border-white">
            TQ
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0">
              <p className="truncate font-display text-base font-bold uppercase tracking-tight text-ink dark:text-paper">
                TadbeerIQ
              </p>
              <p className="truncate font-mono text-[9px] font-bold uppercase tracking-[0.18em] text-sci dark:text-sci-dark">
                LAB // v1.0
              </p>
            </div>
          )}
        </Link>
        {isMobile ? (
          <button
            onClick={() => setMobileOpen(false)}
            className="border-2 border-ink p-1 text-ink hover:bg-ink hover:text-white dark:border-slate-600 dark:text-paper"
          >
            <X className="h-4 w-4" />
          </button>
        ) : (
          <button
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden border-2 border-ink bg-paper p-1 text-ink transition hover:bg-ink hover:text-white lg:inline-flex dark:border-slate-600 dark:bg-ink-800 dark:text-paper dark:hover:bg-sci-dark"
          >
            {collapsed ? <ChevronRight className="h-3.5 w-3.5" /> : <ChevronLeft className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="space-y-1">
            {(!collapsed || isMobile) && (
              <p className="px-2 pb-1.5 font-mono text-[9px] font-bold tracking-[0.18em] text-ink-muted dark:text-slate-500">
                {group.label}
              </p>
            )}
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileOpen(false)}
                  title={collapsed && !isMobile ? item.label : undefined}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2.5 border-2 px-2.5 py-2 font-mono text-[11px] font-bold uppercase tracking-wider transition-all duration-100",
                      collapsed && !isMobile && "justify-center px-2",
                      isActive
                        ? "border-ink bg-sci text-white shadow-brutal-sm dark:border-white"
                        : "border-transparent text-ink-soft hover:border-ink hover:bg-paper-dim dark:text-slate-300 dark:hover:border-slate-600 dark:hover:bg-ink-800"
                    )
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {(!collapsed || isMobile) && (
                    <span className="flex flex-1 items-center justify-between truncate">
                      <span>{item.label}</span>
                      <span className="text-[9px] opacity-60">{item.code}</span>
                    </span>
                  )}
                </NavLink>
              );
            })}
          </div>
        ))}
      </nav>

      {/* User footer */}
      <div className="border-t-2 border-ink p-3 dark:border-slate-700">
        <div
          className={cn(
            "flex items-center gap-2.5 border-2 border-ink bg-paper p-2 dark:border-slate-700 dark:bg-ink-800",
            collapsed && !isMobile && "justify-center"
          )}
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center border-2 border-ink bg-ink font-mono text-xs font-bold text-paper dark:border-white">
            {(user?.full_name?.[0] ?? "U").toUpperCase()}
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0 flex-1">
              <p className="truncate font-display text-xs font-bold text-ink dark:text-paper">
                {user?.full_name}
              </p>
              <p className="truncate font-mono text-[10px] uppercase tracking-wider text-sci dark:text-sci-dark">
                {user?.role}
              </p>
            </div>
          )}
          {(!collapsed || isMobile) && (
            <button
              onClick={logout}
              title="Sign out"
              className="border border-transparent p-1 text-ink hover:border-ink hover:bg-rose-500 hover:text-white dark:text-slate-300"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "sticky top-0 hidden h-screen shrink-0 border-r-2 border-ink transition-all duration-150 lg:block dark:border-slate-700",
          collapsed ? "w-[72px]" : "w-64"
        )}
      >
        {sidebarContent(false)}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-ink/70" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 h-full w-64 border-r-2 border-ink shadow-brutal-lg">
            {sidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b-2 border-ink bg-paper-pure px-4 lg:px-6 dark:border-slate-700 dark:bg-ink-900">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="border-2 border-ink bg-paper p-2 text-ink lg:hidden dark:border-slate-600 dark:bg-ink-800 dark:text-paper"
            >
              <Menu className="h-4 w-4" />
            </button>

            {datasets.length > 0 && activeDataset && (
              <div className="flex min-w-0 items-center gap-2">
                <span className="hidden font-mono text-[10px] font-bold uppercase tracking-widest text-ink-muted md:block">
                  SRC:
                </span>
                <select
                  value={activeDataset.id}
                  onChange={(e) => setActiveDatasetId(e.target.value)}
                  className="input-field max-w-[190px] truncate py-1.5 sm:max-w-xs"
                >
                  {datasets.map((ds) => (
                    <option key={ds.id} value={ds.id}>
                      {ds.name} [{ds.row_count.toLocaleString()}]
                    </option>
                  ))}
                </select>
                <Badge variant={activeDataset.is_demo ? "demo" : "success"} className="hidden sm:inline-flex">
                  {activeDataset.is_demo ? "DEMO" : "REAL"}
                </Badge>
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden items-center gap-1.5 border border-ink bg-emerald-300 px-2 py-1 font-mono text-[10px] font-bold uppercase text-ink md:inline-flex dark:border-emerald-400 dark:bg-emerald-500/20 dark:text-emerald-300">
              <span className="h-1.5 w-1.5 bg-ink dark:bg-emerald-300" />
              PG16 LIVE
            </span>
            <button
              onClick={toggleTheme}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="btn-secondary px-2.5 py-2"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              <span className="hidden sm:inline">{theme === "dark" ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <div className="mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

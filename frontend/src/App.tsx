import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { LoadingState } from "./components/States";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { DatasetProvider } from "./context/DatasetContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AssistantPage } from "./pages/AssistantPage";
import { AuthPage } from "./pages/AuthPage";
import { CustomerIntelligencePage } from "./pages/CustomerIntelligencePage";
import { DataETLPage } from "./pages/DataETLPage";
import { ExecutiveDashboardPage } from "./pages/ExecutiveDashboardPage";
import { FinancialAnalyticsPage } from "./pages/FinancialAnalyticsPage";
import { InventoryAnalyticsPage } from "./pages/InventoryAnalyticsPage";
import { LandingPage } from "./pages/LandingPage";
import { PredictiveAnalyticsPage } from "./pages/PredictiveAnalyticsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SalesAnalyticsPage } from "./pages/SalesAnalyticsPage";
import { SettingsPage } from "./pages/SettingsPage";

function ProtectedWorkspace() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-paper p-6 dark:bg-ink-950">
        <div className="w-full max-w-md">
          <LoadingState label="Restoring your TadbeerIQ session..." />
        </div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;

  return (
    <DatasetProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<ExecutiveDashboardPage />} />
          <Route path="sales" element={<SalesAnalyticsPage />} />
          <Route path="customers" element={<CustomerIntelligencePage />} />
          <Route path="predictive" element={<PredictiveAnalyticsPage />} />
          <Route path="financial" element={<FinancialAnalyticsPage />} />
          <Route path="inventory" element={<InventoryAnalyticsPage />} />
          <Route path="etl" element={<DataETLPage />} />
          <Route path="assistant" element={<AssistantPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/app" replace />} />
        </Route>
      </Routes>
    </DatasetProvider>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<AuthPage />} />
            <Route path="/app/*" element={<ProtectedWorkspace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

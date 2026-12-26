import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "./AuthContext";
import type { Dataset, PaginatedResponse } from "../types/api";

interface DatasetContextValue {
  datasets: Dataset[];
  activeDataset: Dataset | null;
  loading: boolean;
  setActiveDatasetId: (id: string) => void;
  refreshDatasets: (preferId?: string) => Promise<void>;
}

const DatasetContext = createContext<DatasetContextValue | undefined>(undefined);
const ACTIVE_KEY = "analytiq_active_dataset";

export function DatasetProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [activeId, setActiveId] = useState<string | null>(() => localStorage.getItem(ACTIVE_KEY));
  const [loading, setLoading] = useState(false);

  const refreshDatasets = useCallback(
    async (preferId?: string) => {
      if (!user) {
        setDatasets([]);
        return;
      }
      setLoading(true);
      try {
        const { data } = await api.get<PaginatedResponse<Dataset>>("/datasets?page_size=50");
        setDatasets(data.items);
        if (preferId) {
          setActiveId(preferId);
          localStorage.setItem(ACTIVE_KEY, preferId);
        } else if (data.items.length > 0) {
          const exists = data.items.some((d) => d.id === activeId);
          if (!exists) {
            setActiveId(data.items[0].id);
            localStorage.setItem(ACTIVE_KEY, data.items[0].id);
          }
        } else {
          setActiveId(null);
          localStorage.removeItem(ACTIVE_KEY);
        }
      } finally {
        setLoading(false);
      }
    },
    [user, activeId]
  );

  useEffect(() => {
    refreshDatasets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const setActiveDatasetId = useCallback((id: string) => {
    setActiveId(id);
    localStorage.setItem(ACTIVE_KEY, id);
  }, []);

  const activeDataset = datasets.find((d) => d.id === activeId) ?? datasets[0] ?? null;

  return (
    <DatasetContext.Provider
      value={{ datasets, activeDataset, loading, setActiveDatasetId, refreshDatasets }}
    >
      {children}
    </DatasetContext.Provider>
  );
}

export function useDataset() {
  const ctx = useContext(DatasetContext);
  if (!ctx) throw new Error("useDataset must be used inside DatasetProvider");
  return ctx;
}

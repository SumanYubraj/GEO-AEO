import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { useAuth } from "./auth";
import { Brand } from "./types";

const STORAGE_KEY = "airpulse_active_brand";

interface BrandCtx {
  brands: Brand[];
  brand: Brand | null;
  setBrandId: (id: string) => void;
  clearActiveBrand: () => void;
  refreshBrands: () => Promise<void>;
}

const Ctx = createContext<BrandCtx | null>(null);

export function BrandProvider({ children }: { children: ReactNode }) {
  const { me, refreshMe } = useAuth();
  const brands = me?.brands ?? [];
  const [activeId, setActiveId] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY));

  // Reconcile the stored id against the current brand list on every change --
  // if it was archived (possibly from another tab) or never existed, fall
  // back to the first brand rather than 404ing every subsequent request.
  useEffect(() => {
    if (brands.length === 0) {
      if (activeId !== null) setActiveId(null);
      return;
    }
    if (!activeId || !brands.some((b) => b.id === activeId)) {
      setActiveId(brands[0].id);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brands.map((b) => b.id).join(",")]);

  const setBrandId = (id: string) => {
    localStorage.setItem(STORAGE_KEY, id);
    setActiveId(id);
  };

  const clearActiveBrand = () => {
    localStorage.removeItem(STORAGE_KEY);
    setActiveId(null);
  };

  const brand = brands.find((b) => b.id === activeId) ?? brands[0] ?? null;

  return (
    <Ctx.Provider value={{ brands, brand, setBrandId, clearActiveBrand, refreshBrands: refreshMe }}>
      {children}
    </Ctx.Provider>
  );
}

export function useBrand(): BrandCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useBrand must be used inside BrandProvider");
  return ctx;
}

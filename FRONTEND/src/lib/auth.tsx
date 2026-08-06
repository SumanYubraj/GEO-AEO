import { createContext, useContext, useState, useEffect, useCallback, ReactNode } from "react";
import { Me } from "./types";
import { apiPost, apiGet, setToken, clearToken, getToken } from "./api";

interface AuthState {
  me: Me | null;
  loading: boolean;
}

interface AuthCtx extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, orgName: string) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ me: null, loading: true });

  const fetchMe = useCallback(async () => {
    try {
      const me = await apiGet<Me>("/auth/me");
      setState({ me, loading: false });
    } catch {
      clearToken();
      setState({ me: null, loading: false });
    }
  }, []);

  useEffect(() => {
    if (getToken()) {
      fetchMe();
    } else {
      setState({ me: null, loading: false });
    }
  }, [fetchMe]);

  const login = async (email: string, password: string) => {
    const res = await apiPost<{ accessToken: string }>("/auth/login", { email, password });
    setToken(res.accessToken);
    await fetchMe();
  };

  const register = async (email: string, password: string, orgName: string) => {
    const res = await apiPost<{ accessToken: string }>("/auth/register", { email, password, orgName });
    setToken(res.accessToken);
    await fetchMe();
  };

  const logout = () => {
    clearToken();
    setState({ me: null, loading: false });
  };

  return (
    <Ctx.Provider value={{ ...state, login, register, logout, refreshMe: fetchMe }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

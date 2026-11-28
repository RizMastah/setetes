"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { tokens } from "@/lib/api/client";
import { authApi, donorApi } from "@/lib/api/donor";
import type { Me } from "@/lib/api/types";

interface AuthState {
  me: Me | null;
  /** True until the stored session has been checked. */
  loading: boolean;
  reload: () => Promise<Me | null>;
  login: (email: string, password: string) => Promise<Me | null>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    if (!tokens.access && !tokens.refresh) {
      setMe(null);
      setLoading(false);
      return null;
    }
    try {
      const current = await donorApi.me();
      setMe(current);
      return current;
    } catch {
      setMe(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Restore the session stored in this browser.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
  }, [reload]);

  const login = useCallback(
    async (email: string, password: string) => {
      await authApi.login(email, password);
      return reload();
    },
    [reload],
  );

  const logout = useCallback(async () => {
    await authApi.logout();
    setMe(null);
  }, []);

  const value = useMemo(() => ({ me, loading, reload, login, logout }), [me, loading, reload, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

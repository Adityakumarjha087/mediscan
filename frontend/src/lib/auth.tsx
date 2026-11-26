import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, refreshAccess, tokenStore } from "./api";
import type { User } from "./types";

interface AuthCtx {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  completeSocialLogin: (access: string) => Promise<void>;
  setUser: (u: User) => void;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();

  useEffect(() => {
    let cancelled = false;
    tokenStore.onAuthLost(() => setUser(null));
    (async () => {
      // Silent session restore from the httpOnly refresh cookie.
      if (await refreshAccess()) {
        try {
          const me = await api.me();
          if (!cancelled) setUser(me);
        } catch {
          /* ignore */
        }
      }
      if (!cancelled) setLoading(false);
    })();
    return () => {
      cancelled = true;
      tokenStore.onAuthLost(null);
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password);
    tokenStore.set(res.access);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      tokenStore.set(null);
      setUser(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const completeSocialLogin = useCallback(async (access: string) => {
    tokenStore.set(access);
    setUser(await api.me());
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, logout, completeSocialLogin, setUser }),
    [user, loading, login, logout, completeSocialLogin],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

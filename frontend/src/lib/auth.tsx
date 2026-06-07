"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchMe, getToken, login as apiLogin, logout as apiLogout } from "@/lib/api";

interface AuthState {
  ready: boolean;
  username: string | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [username, setUsername] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      if (getToken()) {
        try {
          const me = await fetchMe();
          if (active) setUsername(me.username);
        } catch {
          if (active) setUsername(null);
        }
      }
      if (active) setReady(true);
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (u: string, p: string) => {
    const data = await apiLogin(u, p);
    setUsername(data.username);
  }, []);

  const logout = useCallback(() => {
    apiLogout();
    setUsername(null);
  }, []);

  return (
    <AuthContext.Provider value={{ ready, username, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

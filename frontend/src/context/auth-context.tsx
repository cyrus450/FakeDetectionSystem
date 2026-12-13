"use client";

import { createContext, ReactNode, useCallback, useEffect, useState } from "react";

import AuthService from "@/services/auth.service";
import { AuthContextType, User } from "@/types/auth";

export const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    AuthService.logout();
    setUser(null);
    setToken(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const response = await AuthService.me();
    setUser(response.logged_in_user);
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      const storedToken = AuthService.getToken();
      await Promise.resolve();
      if (!active) return;
      if (!storedToken) {
        setLoading(false);
        return;
      }
      setToken(storedToken);
      try {
        const response = await AuthService.me();
        if (active) setUser(response.logged_in_user);
      } catch {
        AuthService.logout();
        if (active) {
          setToken(null);
          setUser(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await AuthService.login({ email, password });
    setToken(response.access_token);
    await refreshUser();
  }, [refreshUser]);

  const register = useCallback(async (name: string, email: string, password: string) => {
    await AuthService.register({ name, email, password });
  }, []);

  return <AuthContext.Provider value={{ user, token, loading, login, register, logout, refreshUser }}>{children}</AuthContext.Provider>;
}

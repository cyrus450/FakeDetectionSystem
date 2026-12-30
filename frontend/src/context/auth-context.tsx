"use client";

import { useRouter } from "next/navigation";
import { createContext, ReactNode, useCallback, useEffect, useState } from "react";

import api from "@/lib/api";
import AuthService from "@/services/auth.service";
import { AuthContextType, User } from "@/types/auth";

export const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    AuthService.logout();
    setUser(null);
    setToken(null);
  }, []);

  useEffect(() => {
    const interceptor = api.interceptors.response.use(undefined, (error) => {
      if (error.response?.status !== 401) return Promise.reject(error);

      // Ignore late failures from requests sent before a new sign-in.
      const currentToken = AuthService.getToken();
      if (!currentToken || error.config?.headers?.Authorization === `Bearer ${currentToken}`) {
        if (currentToken) setSessionExpired(true);
        logout();
        // WorkspaceGate handles protected pages. Keep login errors on the form.
        if (window.location.pathname === "/register") router.replace("/login");
      }
      return Promise.reject(error);
    });
    return () => api.interceptors.response.eject(interceptor);
  }, [logout, router]);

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
        if (active && AuthService.getToken() === storedToken) setUser(response.logged_in_user);
      } catch {
        if (active && AuthService.getToken() === storedToken) logout();
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [logout]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await AuthService.login({ email, password });
    setSessionExpired(false);
    setToken(response.access_token);
    await refreshUser();
  }, [refreshUser]);

  const register = useCallback(async (name: string, email: string, password: string) => {
    await AuthService.register({ name, email, password });
  }, []);

  return <AuthContext.Provider value={{ user, token, loading, sessionExpired, login, register, logout, refreshUser }}>{children}</AuthContext.Provider>;
}

"use client";

import {
  createContext,
  ReactNode,
  useContext,
  useEffect,
  useState,
  useCallback,
} from "react";

import HistoryService from "@/services/history.service";

import { HistoryItem } from "@/types/history";
import { useAuth } from "@/hooks/use-auth";
import { getApiErrorMessage } from "@/lib/api";

interface HistoryContextType {

  history: HistoryItem[];

  loading: boolean;

  error: string;

  refreshHistory: () => Promise<void>;

}

const HistoryContext =
  createContext<HistoryContextType | null>(null);

interface Props {

  children: ReactNode;

}

export function HistoryProvider({

  children,

}: Props) {

  const { token, loading: authLoading } = useAuth();

  const [history, setHistory] =
    useState<HistoryItem[]>([]);

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");

  const refreshHistory = useCallback(async () => {

    if (!token) {
      setHistory([]);
      setError("");
      setLoading(false);
      return;
    }

    try {

      setLoading(true);

      setError("");

      const data =
        await HistoryService.getHistory();

      setHistory(data);

    } catch (err) {

      setError(getApiErrorMessage(err));

    } finally {

      setLoading(false);

    }

  }, [token]);

  useEffect(() => {
    if (!authLoading) {
      const task = window.setTimeout(() => { void refreshHistory(); }, 0);
      return () => window.clearTimeout(task);
    }

  }, [authLoading, refreshHistory]);

  return (

    <HistoryContext.Provider

      value={{

        history,

        loading,

        error,

        refreshHistory,

      }}

    >

      {children}

    </HistoryContext.Provider>

  );

}

export function useHistoryContext() {

  const context =
    useContext(HistoryContext);

  if (!context) {

    throw new Error(

      "useHistoryContext must be used within a HistoryProvider"

    );

  }

  return context;

}

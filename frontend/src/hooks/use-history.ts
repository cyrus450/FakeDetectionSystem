"use client";

import { useHistoryContext } from "@/context/history-context";

export function useHistory() {
  return useHistoryContext();
}

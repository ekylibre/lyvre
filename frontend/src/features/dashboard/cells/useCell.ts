// Données d'une cellule : une requête par cellule (NFR-1), clé = type, réglages et exercice.
import { useQuery } from "@tanstack/react-query";
import { api } from "../../../api/client";
import type { CellResponse, LayoutCell } from "./types";

export const CELL_KEY = ["dashboard-cell"] as const;

/** Exercice et réglages de la cellule en paramètres (`?fy_id=3&bank_account_id=2`) ; réglages nuls omis. */
export function cellQuery(cell: LayoutCell, fyId: number): string {
  const params = new URLSearchParams({ fy_id: String(fyId) });
  for (const [name, value] of Object.entries(cell.settings ?? {})) {
    if (value !== null && value !== undefined && value !== "") params.set(name, String(value));
  }
  return params.toString();
}

export function useCell<T>(cell: LayoutCell, fyId: number) {
  return useQuery({
    queryKey: [...CELL_KEY, cell.type, cell.settings, fyId],
    queryFn: () => api.get<CellResponse<T>>(`/api/v1/dashboard/cells/${encodeURIComponent(cell.type)}?${cellQuery(cell, fyId)}`),
    placeholderData: (prev) => prev,
  });
}

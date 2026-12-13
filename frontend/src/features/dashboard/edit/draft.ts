// Brouillon du tableau en mode « Modifier » (lot TB2, design § 8.2) : opérations pures sur la liste des cellules,
// appelées par la grille modifiable ; rien n'est envoyé au serveur avant « Enregistrer ».
import type { CatalogEntry, CellSize, LayoutCell } from "../cells/types";

export const MAX_CELLS = 30;

/** Déplace la cellule d'indice `from` à l'indice `to` (bornes respectées). */
export function moveCell(cells: LayoutCell[], from: number, to: number): LayoutCell[] {
  if (from === to || from < 0 || from >= cells.length || to < 0 || to >= cells.length) return cells;
  const next = [...cells];
  const [cell] = next.splice(from, 1);
  next.splice(to, 0, cell);
  return next;
}

export function resizeCell(cells: LayoutCell[], id: string, size: CellSize): LayoutCell[] {
  return cells.map((c) => (c.id === id ? { ...c, size } : c));
}

export function removeCell(cells: LayoutCell[], id: string): LayoutCell[] {
  return cells.filter((c) => c.id !== id);
}

export function updateSettings(cells: LayoutCell[], id: string, settings: Record<string, unknown>): LayoutCell[] {
  return cells.map((c) => (c.id === id ? { ...c, settings } : c));
}

/** Identifiant libre dans le tableau (un type peut revenir plusieurs fois, C-2). */
export function newCellId(cells: LayoutCell[]): string {
  const used = new Set(cells.map((c) => c.id));
  let n = cells.length + 1;
  while (used.has(`c${n}`)) n += 1;
  return `c${n}`;
}

/** Ajoute une cellule du catalogue en fin de tableau, à sa taille par défaut. */
export function addCell(cells: LayoutCell[], entry: CatalogEntry, settings: Record<string, unknown> = {}): LayoutCell[] {
  if (cells.length >= MAX_CELLS) return cells;
  return [...cells, { id: newCellId(cells), type: entry.key, size: entry.default_size, settings }];
}

/** Clé « déjà affichée » d'une cellule : son type, ou la calculette choisie pour une cellule calculette (lot TB4). */
export function usedKey(cell: Pick<LayoutCell, "type" | "settings">): string {
  return cell.type === "calculator" ? `calculator:${String(cell.settings?.code ?? "")}` : cell.type;
}

/** Versions « 2026.12.5 » comparées nombre par nombre ; `since` plus récent que la dernière version vue → « Nouveau ». */
export function isNewer(since: string | null | undefined, seen: string | null | undefined): boolean {
  if (!since || !seen) return false;
  const a = since.split(".").map(Number), b = seen.split(".").map(Number);
  for (let i = 0; i < Math.max(a.length, b.length); i += 1) {
    const d = (a[i] ?? 0) - (b[i] ?? 0);
    if (d) return d > 0;
  }
  return false;
}

export const SIZE_LABELS: Record<CellSize, string> = { small: "S", medium: "M", large: "L" };
export const SIZE_NAMES: Record<CellSize, string> = { small: "petite", medium: "moyenne", large: "large" };

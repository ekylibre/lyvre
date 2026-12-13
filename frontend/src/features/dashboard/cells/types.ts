// Tableau de bord paramétrable (lot TB1, claudedocs/design_tableau_de_bord_parametrable.md § 3.2 et § 7).
import type { ReportMeta } from "../../reports/ReportFrame";

export type CellSize = "small" | "medium" | "large";

export interface LayoutCell { id: string; type: string; size: CellSize; settings: Record<string, unknown> }

/** Réglage d'une cellule (lot TB2, app/services/dashboard/catalog.py) : choix fixe, ou identifiant pris dans une liste
 * de `GET /dashboard/settings-options` (`source`). Absent ou nul : valeur par défaut. */
export interface SettingSpec {
  label: string; kind: "choice" | "option"; default?: string | number | null;
  choices?: { value: string; label: string }[]; source?: keyof SettingsOptions;
}

export interface SettingsOptions {
  bank_accounts: Option[]; loans: Option[]; activities: Option[]; campaigns: Option[]; calculators: Option[];
}
/** `kind` (calculettes, lot TB4) : A sur les données de la structure, B réglementaire (échéance), C dernière simulation. */
export interface Option { value: string; label: string; group?: string; kind?: "A" | "B" | "C" }

export interface CatalogEntry {
  key: string; family: string; label: string; description: string; sizes: CellSize[]; default_size: CellSize;
  settings_schema: Record<string, SettingSpec>; link: string | null;
  /** Version d'apparition (pastille « Nouveau ») ; null pour les cellules de l'ancien tableau. */
  since: string | null;
}

export interface DashboardLayout {
  layout: { version: number; cells: LayoutCell[] };
  is_default: boolean;
  catalog: CatalogEntry[];
  meta: ReportMeta;
}

/** Réponse de `GET /dashboard/cells/<type>` : `data` nul = rien à montrer pour cet exercice (cellule masquée). */
export interface CellResponse<T> { data: T | null; link: string | null }

export interface CellProps { cell: LayoutCell; fyId: number }

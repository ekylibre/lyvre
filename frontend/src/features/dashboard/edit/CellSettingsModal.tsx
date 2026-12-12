// Réglages d'une cellule (lot TB2, design § 8.2) : un champ par entrée de `settings_schema` ; les listes (comptes,
// emprunts, activités, campagnes, calculettes) viennent de `GET /dashboard/settings-options`.
import { useState } from "react";
import { Button, Group, Modal, Select, Stack } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../../api/client";
import type { CatalogEntry, LayoutCell, SettingsOptions } from "../cells/types";

export const SETTINGS_OPTIONS_KEY = ["dashboard-settings-options"] as const;

/** Listes de choix des réglages (comptes, emprunts, activités, campagnes, calculettes), en cache une minute. */
export function useSettingsOptions(enabled: boolean) {
  return useQuery({
    queryKey: SETTINGS_OPTIONS_KEY, enabled, staleTime: 60_000,
    queryFn: () => api.get<SettingsOptions>("/api/v1/dashboard/settings-options"),
  });
}

/** Nom d'une cellule dans l'édition : la calculette choisie pour une cellule calculette (lot TB4), sinon le type. */
export function cellName(cell: LayoutCell, entry: CatalogEntry | undefined, options?: SettingsOptions): string {
  if (cell.type === "calculator") {
    const tool = options?.calculators.find((o) => o.value === String(cell.settings?.code ?? ""));
    if (tool) return tool.label;
  }
  return entry?.label ?? cell.type;
}

export function CellSettingsModal({ cell, entry, onClose, onSave }: {
  cell: LayoutCell; entry: CatalogEntry; onClose: () => void; onSave: (settings: Record<string, unknown>) => void;
}) {
  const needsOptions = Object.values(entry.settings_schema).some((s) => s.kind === "option");
  const { data: options } = useSettingsOptions(needsOptions);
  const [values, setValues] = useState<Record<string, string | null>>(() => Object.fromEntries(
    Object.keys(entry.settings_schema).map((name) => {
      const v = cell.settings?.[name];
      return [name, v === null || v === undefined ? null : String(v)];
    })));
  const save = () => {
    const out: Record<string, unknown> = {};
    for (const [name, spec] of Object.entries(entry.settings_schema)) {
      const v = values[name];
      if (v === null || v === "") continue;
      out[name] = spec.kind === "option" && /^\d+$/.test(v) ? Number(v) : v;
    }
    onSave(out);
  };
  return (
    <Modal opened onClose={onClose} title={`Réglages : ${entry.label}`}>
      <Stack>
        {Object.entries(entry.settings_schema).map(([name, spec]) => {
          const data = spec.kind === "choice" ? spec.choices ?? []
            : (spec.source && options?.[spec.source]) ?? [];
          return (
            <Select key={name} label={spec.label} data={data.map((o) => ({ value: String(o.value), label: o.label }))}
              value={values[name]} clearable placeholder="Par défaut"
              onChange={(v) => setValues((old) => ({ ...old, [name]: v }))} />
          );
        })}
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Annuler</Button>
          <Button onClick={save}>Appliquer</Button>
        </Group>
      </Stack>
    </Modal>
  );
}

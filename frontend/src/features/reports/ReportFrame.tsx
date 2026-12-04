// Cadre commun des états : titre, exercice (URL), menu « Exporter » (PDF, Excel, LibreOffice, CSV produits par
// le serveur, lot B, claudedocs/design_editions_exports.md § 7), actions éventuelles.
import type { ReactNode } from "react";
import { Alert, Button, Center, Loader, Menu, Select } from "@mantine/core";
import { ChevronDown, Download } from "lucide-react";
import { FilterBar } from "../../components/FilterBar";
import { PageHeader } from "../../components/PageHeader";
import { formatDate } from "../../lib/format";

export interface FiscalYearRef { id: number; label: string; start_date: string; end_date: string }
export interface ReportMeta {
  fiscal_years: { value: string; label: string }[];
  fiscal_year: FiscalYearRef | null;
  previous: FiscalYearRef | null;
}

/** Une édition à exporter : `edition` de l'API (`balance`, `grand-livre`…), paramètres de l'écran (tri, compte…). */
export interface ExportSpec { edition: string; label?: string; params?: Record<string, string> }

export const EXPORT_FORMATS = [
  { format: "pdf", label: "PDF" }, { format: "xlsx", label: "Excel (XLSX)" },
  { format: "ods", label: "LibreOffice (ODS)" }, { format: "csv", label: "CSV" },
] as const;

/** URL du fichier : exercice affiché et paramètres de l'écran (les vides sont omis). */
export function exportUrl(spec: ExportSpec, format: string, fyId: string): string {
  const query = new URLSearchParams();
  if (fyId) query.set("fy_id", fyId);
  for (const [key, value] of Object.entries(spec.params ?? {})) if (value) query.set(key, value);
  const qs = query.toString();
  return `/api/v1/reports/${spec.edition}/export.${format}${qs ? `?${qs}` : ""}`;
}

function ExportMenu({ title, exports, fyId }: { title: string; exports: ExportSpec[]; fyId: string }) {
  return (
    <Menu position="bottom-end" withinPortal>
      <Menu.Target>
        <Button variant="default" leftSection={<Download size={18} />} rightSection={<ChevronDown size={16} />}>
          Exporter
        </Button>
      </Menu.Target>
      <Menu.Dropdown>
        {exports.map((spec, i) => [
          spec.label ? <Menu.Label key={`l${i}`}>{spec.label}</Menu.Label> : null,
          ...EXPORT_FORMATS.map((f) => (
            <Menu.Item key={`${i}-${f.format}`} component="a" href={exportUrl(spec, f.format, fyId)} download
              aria-label={`Télécharger « ${spec.label ?? title} » en ${f.label}`}>{f.label}</Menu.Item>
          )),
        ])}
      </Menu.Dropdown>
    </Menu>
  );
}

export function ReportFrame({ title, meta, fyId, onFyChange, actions, exports, filters, loading, children }: {
  title: string; meta: ReportMeta | undefined; fyId: string; onFyChange: (id: string) => void;
  actions?: ReactNode; exports?: ExportSpec[]; filters?: ReactNode; loading: boolean; children: ReactNode;
}) {
  const fy = meta?.fiscal_year;
  const shownFy = fyId || (fy ? String(fy.id) : "");
  return (
    <>
      <PageHeader title={title}
        description={fy ? `Exercice ${fy.label} (${formatDate(fy.start_date)} – ${formatDate(fy.end_date)})`
          + (meta?.previous ? `, comparé à ${meta.previous.label}` : "") : undefined}
        actions={<>{actions}{fy && exports?.length ? <ExportMenu title={title} exports={exports} fyId={shownFy} /> : null}</>} />
      <FilterBar>
        <Select label="Exercice" data={meta?.fiscal_years ?? []} value={fyId || (fy ? String(fy.id) : null)} w={180}
          allowDeselect={false} onChange={(v) => onFyChange(v ?? "")} />
        {filters}
      </FilterBar>
      {loading && !meta ? <Center h={200}><Loader /></Center>
        : !fy ? <Alert color="paille">Aucun exercice ouvert : créez-en un dans Compta › Exercices.</Alert>
          : children}
    </>
  );
}

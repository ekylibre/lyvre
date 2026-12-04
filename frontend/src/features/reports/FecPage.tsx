// Édition « Export FEC » (lot C, F4) : à tout moment, brouillards compris ou non, sans rien valider. Synthèse
// avant téléchargement (lignes, écritures, totaux, contrôles et relecture), FEC réglementaire et vue tableur.
import type { ReactNode } from "react";
import { Alert, Badge, Button, Group, List, Menu, Paper, SegmentedControl, SimpleGrid, Stack, Text } from "@mantine/core";
import { ChevronDown, Download } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useUrlParams } from "../../components/FilterBar";
import { MoneyText } from "../../components/Money";
import { ReportFrame, type ReportMeta } from "./ReportFrame";

interface FecExport { label: string; format: string; url: string }
interface FecItem {
  scope: string; available: boolean; errors: string[]; warnings: string[]; problems: string[];
  filename?: string; provisional?: boolean; frozen?: boolean; sha256?: string; drafts?: number;
  stats?: { lines: number; entries: number; total_debit_cents: number; total_credit_cents: number };
  exports: FecExport[];
}
interface Response { item: FecItem | null; meta: ReportMeta }

const SCOPES = [
  { value: "all", label: "Validées et brouillards" },
  { value: "validated", label: "Validées seulement" },
];

function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Paper withBorder p="sm">
      <Text size="xs" c="dimmed">{label}</Text>
      <Text fw={700} size="lg" className="lv-num">{children}</Text>
    </Paper>
  );
}

function Problems({ color, title, items }: { color: string; title: string; items: string[] }) {
  return (
    <Alert color={color} title={title}>
      <List size="sm">{items.map((x) => <List.Item key={x}>{x}</List.Item>)}</List>
    </Alert>
  );
}

export default function FecPage() {
  const [params, setParams] = useUrlParams({ fy_id: "", scope: "all" });
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  const { data, isFetching } = useQuery({
    queryKey: ["reports", "fec", query], placeholderData: (prev) => prev,
    queryFn: () => api.get<Response>(`/api/v1/reports/fec${query ? `?${query}` : ""}`),
  });
  const item = data?.item;
  const fec = item?.exports.find((x) => x.format === "txt");
  const sheets = item?.exports.filter((x) => x.format !== "txt") ?? [];
  const drafts = item?.drafts ?? 0;
  return (
    <ReportFrame title="Export FEC" meta={data?.meta} fyId={params.fy_id} onFyChange={(fy_id) => setParams({ fy_id })}
      loading={isFetching}
      filters={!item?.frozen && (
        <SegmentedControl aria-label="Écritures exportées" data={SCOPES} value={params.scope || "all"}
          onChange={(scope) => setParams({ scope })} />
      )}
      actions={item?.available && fec && <>
        <Button component="a" href={fec.url} download leftSection={<Download size={18} />}
          aria-label={`Télécharger le FEC ${item.filename ?? ""}`.trim()}>Télécharger le FEC</Button>
        <Menu position="bottom-end" withinPortal>
          <Menu.Target>
            <Button variant="default" rightSection={<ChevronDown size={16} />}>Vue tableur</Button>
          </Menu.Target>
          <Menu.Dropdown>
            <Menu.Label>Contrôle, non déposable</Menu.Label>
            {sheets.map((x) => (
              <Menu.Item key={x.format} component="a" href={x.url} download
                aria-label={`Télécharger la vue tableur du FEC en ${x.label}`}>{x.label}</Menu.Item>
            ))}
          </Menu.Dropdown>
        </Menu>
      </>}>
      {item && (
        <Stack gap="md">
          {item.available && (
            <Group gap="sm">
              <Badge size="lg" color={item.provisional ? "red" : "green"} variant="light">
                {item.provisional ? "Provisoire" : "Définitif"}
              </Badge>
              <Text size="sm" className="lv-num">{item.filename}</Text>
              {item.frozen && (
                <Text size="sm" c="dimmed">Fichier figé à la clôture — SHA-256 <span className="lv-num">{item.sha256}</span></Text>
              )}
            </Group>
          )}
          {item.available && !item.frozen && (
            <Text size="sm" c="dimmed">
              {drafts > 0
                ? `${drafts} brouillard${drafts > 1 ? "s" : ""} numéroté${drafts > 1 ? "s" : ""} provisoirement dans le fichier : aucune écriture n'est validée par cet export.`
                : "Aucune écriture n'est validée par cet export."}
            </Text>
          )}
          {item.errors.length > 0 && <Problems color="red" title="Le FEC ne peut pas être produit" items={item.errors} />}
          {item.stats && (
            <SimpleGrid cols={{ base: 2, md: 4 }}>
              <Figure label="Lignes">{item.stats.lines.toLocaleString("fr-FR")}</Figure>
              <Figure label="Écritures">{item.stats.entries.toLocaleString("fr-FR")}</Figure>
              <Figure label="Total débit"><MoneyText cents={item.stats.total_debit_cents} /></Figure>
              <Figure label="Total crédit"><MoneyText cents={item.stats.total_credit_cents} /></Figure>
            </SimpleGrid>
          )}
          {item.available && (item.problems.length > 0
            ? <Problems color="orange" title="Anomalies à la relecture du fichier" items={item.problems} />
            : <Alert color="green" title="Relecture du fichier">Format conforme, écritures équilibrées, numérotation continue.</Alert>)}
          {item.warnings.length > 0 && <Problems color="yellow" title="Avertissements" items={item.warnings} />}
        </Stack>
      )}
    </ReportFrame>
  );
}

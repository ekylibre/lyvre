// Éditions du lot D (F5) : journaux, balance âgée, immobilisations, simulation des amortissements, stocks.
// Écran générique : le document de l'édition tel que l'exportent les fichiers (mêmes lignes, mêmes totaux),
// `GET /api/v1/reports/<édition>/view`, avec les filtres propres à chaque édition.
import { Alert, Paper, Select, Switch, Table, Text, TextInput, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { api } from "../../api/client";
import { useUrlParams } from "../../components/FilterBar";
import { MoneyText } from "../../components/Money";
import { ReportFrame, type ReportMeta } from "./ReportFrame";

interface DocColumn { key: string; title: string; kind: string }
interface DocRow { kind: string; indent: number; cells: Record<string, string | number | null> }
interface DocSection { title: string | null; rows: DocRow[]; footer: DocRow[] }
interface DocBlock { title: string | null; columns: DocColumn[]; sections: DocSection[] }
export interface EditionDoc { edition: string; title: string; status: string; subtitle: string | null; blocks: DocBlock[] }
interface Response { item: EditionDoc | null; meta: ReportMeta & { journals: { value: string; label: string }[] } }

const TITLES: Record<string, string> = {
  journaux: "Journaux", "balance-agee": "Balance âgée des tiers", immobilisations: "Liste des immobilisations",
  amortissements: "Simulation des amortissements", echeancier: "Échéancier des emprunts", stocks: "Détail des stocks",
};
const ROW_CLASS: Record<string, string> = {
  group: "lv-row-subtotal", footer: "lv-row-class", class: "lv-row-class", carry: "lv-row-class",
  total: "lv-row-total", result: "lv-row-total",
};
const STRONG = new Set(["group", "footer", "class", "total", "result", "carry", "subhead", "section"]);
const RIGHT = new Set(["money", "balance", "quantity"]);

function formatCell(value: string | number | null | undefined, kind: string, rowKind: string) {
  if (value === null || value === undefined || value === "") return null;
  if (kind === "money" || kind === "balance") {
    return value === 0 && !STRONG.has(rowKind) ? null : <MoneyText cents={Number(value)} />;
  }
  if (kind === "date") return new Date(`${value}T00:00:00`).toLocaleDateString("fr-FR");
  if (kind === "quantity") return Number(value).toLocaleString("fr-FR", { maximumFractionDigits: 3 });
  return String(value);
}

function DocTable({ block }: { block: DocBlock }) {
  const width = block.columns.length;
  const row = (r: DocRow, key: string) => (
    <Table.Tr key={key} className={ROW_CLASS[r.kind]}>
      {block.columns.map((c) => (
        <Table.Td key={c.key} ta={RIGHT.has(c.kind) ? "right" : undefined} className={RIGHT.has(c.kind) ? "lv-num" : undefined}
          pl={c.key === "label" && r.indent ? 12 + r.indent * 16 : undefined} fw={STRONG.has(r.kind) ? 700 : undefined}
          style={{ whiteSpace: c.kind === "text" ? undefined : "nowrap" }}>
          {formatCell(r.cells[c.key], c.kind, r.kind)}
        </Table.Td>
      ))}
    </Table.Tr>
  );
  return (
    <Paper p={0} mb="lg" style={{ overflowX: "auto" }}>
      {block.title && <Title order={3} size="h5" p="sm">{block.title}</Title>}
      <Table verticalSpacing={4} fz="sm">
        <Table.Thead bg="var(--lv-sauge)">
          <Table.Tr>{block.columns.map((c) => (
            <Table.Th key={c.key} ta={RIGHT.has(c.kind) ? "right" : undefined} style={{ whiteSpace: "nowrap" }}>{c.title}</Table.Th>
          ))}</Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {block.sections.map((s, i) => [
            s.title ? (
              <Table.Tr key={`b${i}`} bg="var(--lv-surface-sunken)">
                <Table.Td colSpan={width}><Text fw={700} size="sm">{s.title}</Text></Table.Td>
              </Table.Tr>
            ) : null,
            ...s.rows.map((r, j) => row(r, `${i}-${j}`)),
            ...s.footer.map((r, j) => row(r, `${i}-f${j}`)),
          ])}
        </Table.Tbody>
      </Table>
    </Paper>
  );
}

export default function EditionPage() {
  const edition = useParams().edition ?? "";
  const [params, setParams] = useUrlParams({ fy_id: "", journal_id: "", start: "", end: "", centralized: "", as_of: "" });
  const own = Object.entries(params).filter(([k, v]) => v && k !== "fy_id");
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  const { data, isFetching, error } = useQuery({
    queryKey: ["reports", "edition", edition, query], placeholderData: (prev) => prev,
    queryFn: () => api.get<Response>(`/api/v1/reports/${edition}/view${query ? `?${query}` : ""}`),
  });
  const item = data?.item;
  const fy = data?.meta?.fiscal_year;
  const filters = edition === "journaux" ? <>
    <Select label="Journal" placeholder="Tous les journaux" clearable data={data?.meta.journals ?? []} w={260}
      value={params.journal_id || null} onChange={(v) => setParams({ journal_id: v ?? "" })} />
    <TextInput type="date" label="Du" value={params.start || fy?.start_date || ""} min={fy?.start_date} max={fy?.end_date}
      onChange={(e) => setParams({ start: e.currentTarget.value })} />
    <TextInput type="date" label="Au" value={params.end || fy?.end_date || ""} min={fy?.start_date} max={fy?.end_date}
      onChange={(e) => setParams({ end: e.currentTarget.value })} />
    <Switch label="Centralisation mensuelle" checked={params.centralized === "1"} mt="lg"
      onChange={(e) => setParams({ centralized: e.currentTarget.checked ? "1" : "" })} />
  </> : edition === "balance-agee" ? (
    <TextInput type="date" label="Situation au" value={params.as_of || fy?.end_date || ""} min={fy?.start_date}
      max={fy?.end_date} onChange={(e) => setParams({ as_of: e.currentTarget.value })} />
  ) : undefined;
  return (
    <ReportFrame title={item?.title ?? TITLES[edition] ?? "Édition"} meta={data?.meta} fyId={params.fy_id}
      onFyChange={(fy_id) => setParams({ fy_id })} loading={isFetching} filters={filters}
      exports={[{ edition, params: Object.fromEntries(own) }]}>
      {error && <Alert color="red">{(error as Error).message}</Alert>}
      {item && <>
        <Text size="sm" fw={600} c={item.status === "PROVISOIRE" ? "red" : "green"} mb={4}>{item.status}</Text>
        {item.subtitle && <Text size="sm" c="dimmed" mb="md">{item.subtitle}</Text>}
        {item.blocks.map((b, i) => <DocTable key={i} block={b} />)}
      </>}
    </ReportFrame>
  );
}

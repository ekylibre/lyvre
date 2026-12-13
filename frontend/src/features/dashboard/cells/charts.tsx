// Cellules graphiques (lot TB1) : résultat, ventes et solde bancaire mensuels de l'exercice (Mantine Charts, FM6).
import { AreaChart, BarChart, CompositeChart } from "@mantine/charts";
import { EUROS_Y_AXIS, formatEuros } from "../../../lib/format";
import type { LayoutCell } from "./types";
import { CellSkeleton, ChartCard } from "./StatTile";
import type { CellProps } from "./types";
import { useCell } from "./useCell";

const euros = (value: number) => formatEuros(Math.round(value * 100));

interface Monthly<T> { monthly: (T & { month: string })[] }

/** Réglage `period` (lot TB3) : les 12 derniers mois plutôt que l'exercice choisi. */
const span = (cell: LayoutCell) => (cell.settings?.period === "rolling12" ? " (12 derniers mois)" : "");

function useMonthly<T>({ cell, fyId }: CellProps) {
  const { data, error, isPending } = useCell<T>(cell, fyId);
  if (error) throw error;
  return { pending: isPending, data: data?.data ?? null };
}

export function ChartResultCell(props: CellProps) {
  const { pending, data } = useMonthly<Monthly<{ produits: number; charges: number; net: number }>>(props);
  if (pending) return <CellSkeleton h={340} />;
  if (!data) return null;
  return (
    <ChartCard title={`Résultat mensuel${span(props.cell)}`}>
      <CompositeChart h={300} data={data.monthly} yAxisProps={EUROS_Y_AXIS} dataKey="month" valueFormatter={euros} withLegend
        series={[
          { name: "produits", label: "Produits", color: "lichen.7", type: "bar" },
          { name: "charges", label: "Charges", color: "ardoise.5", type: "bar" },
          { name: "net", label: "Net", color: "paille.6", type: "line" },
        ]} />
    </ChartCard>
  );
}

export function ChartSalesCell(props: CellProps) {
  const { pending, data } = useMonthly<Monthly<{ ventes: number; pos: number; factures: number }> & { odoo: boolean }>(props);
  if (pending) return <CellSkeleton h={340} />;
  if (!data) return null;
  return (
    <ChartCard title={`Ventes mensuelles${span(props.cell)}`}>
      <BarChart h={260} data={data.monthly} yAxisProps={EUROS_Y_AXIS} dataKey="month" valueFormatter={euros} withLegend
        series={[
          { name: "ventes", label: "Ventes (70x)", color: "lichen.7" },
          ...(data.odoo ? [{ name: "pos", label: "Caisse", color: "ardoise.5" },
            { name: "factures", label: "Factures Odoo", color: "paille.6" }] : []),
        ]} />
    </ChartCard>
  );
}

export function ChartBankCell(props: CellProps) {
  const { pending, data } = useMonthly<Monthly<{ solde: number }> & { label?: string | null }>(props);
  if (pending) return <CellSkeleton h={340} />;
  if (!data) return null;
  return (
    <ChartCard title={`Solde ${data.label ?? "bancaire"} (fin de mois)${span(props.cell)}`}>
      <AreaChart h={260} data={data.monthly} yAxisProps={EUROS_Y_AXIS} dataKey="month" valueFormatter={euros} curveType="monotone"
        series={[{ name: "solde", label: "Solde", color: "lichen.7" }]} />
    </ChartCard>
  );
}

/** Marges par activité (lot TB3) : produit, marge brute et résultat de chaque production de l'exercice. */
export function ChartMarginsCell(props: CellProps) {
  const { pending, data } = useMonthly<{ campaign: number | null; rows: { label: string; produit: number; marge: number; resultat: number }[] }>(props);
  if (pending) return <CellSkeleton h={340} />;
  if (!data) return null;
  return (
    <ChartCard title={`Marges par activité${data.campaign ? ` (campagne ${data.campaign})` : ""}`}>
      <BarChart h={260} data={data.rows} yAxisProps={EUROS_Y_AXIS} dataKey="label" valueFormatter={euros} withLegend
        series={[
          { name: "produit", label: "Produit", color: "ardoise.5" },
          { name: "marge", label: "Marge brute", color: "lichen.7" },
          { name: "resultat", label: "Résultat", color: "paille.6" },
        ]} />
    </ChartCard>
  );
}

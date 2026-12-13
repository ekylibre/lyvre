// Cellules d'indicateurs du lot TB3 : solde bancaire, TVA due, stocks, aides PAC, emprunts. Chacune montre la valeur
// de son écran de détail (même service côté serveur) ; une cellule sans données est masquée.
import { Text } from "@mantine/core";
import { MoneyText } from "../../../components/Money";
import { formatDate, formatEuros } from "../../../lib/format";
import { Tile } from "./indicators";
import { StatTile } from "./StatTile";
import type { CellProps } from "./types";

export function BankBalanceCell(props: CellProps) {
  return <Tile<{ cents: number; at: string; bank_cents: number | null; label: string | null; count: number }> {...props}
    render={(d) => (
      <StatTile icon="landmark" label={d.label ? `Solde ${d.label}` : "Trésorerie"}
        meta={[d.label ? null : `${d.count} compte(s)`, `au ${formatDate(d.at)}`,
          d.bank_cents !== null && d.bank_cents !== d.cents ? `relevés ${formatEuros(d.bank_cents)}` : null]
          .filter(Boolean).join(", ")}>
        <MoneyText cents={d.cents} c={d.cents < 0 ? "var(--lv-brique)" : undefined} />
      </StatTile>)} />;
}

export function VatDueCell(props: CellProps) {
  return <Tile<{ cents: number; declared_cents: number; pending_cents: number; at: string }> {...props} render={(d) => (
    <StatTile icon="receipt-text" label={d.cents >= 0 ? "TVA due" : "Crédit de TVA"}
      meta={`Déclarée ${formatEuros(d.declared_cents)} · en cours ${formatEuros(d.pending_cents)}, au ${formatDate(d.at)}`}>
      <MoneyText cents={Math.abs(d.cents)} />
    </StatTile>)} />;
}

export function StockCell(props: CellProps) {
  return <Tile<{ cents: number; fiscal_cents: number; at: string; fiscal_year: string }> {...props} render={(d) => (
    <StatTile icon="boxes" label="Stocks" meta={`Inventaire au ${formatDate(d.at)}${d.fiscal_cents !== d.cents
      ? ` · valeur fiscale ${formatEuros(d.fiscal_cents)}` : ""}`}>
      <MoneyText cents={d.cents} />
    </StatTile>)} />;
}

export function PacAidsCell(props: CellProps) {
  return <Tile<{ campaign: number; count: number; acquired_cents: number; paid_cents: number; remaining_cents: number }> {...props}
    render={(d) => (
      <StatTile icon="sprout" label={`Aides ${d.campaign}`} meta={`${d.count} dossier(s) · reçu ${formatEuros(d.paid_cents)}`}>
        <MoneyText cents={d.remaining_cents} />
        <Text component="span" size="sm" c="dimmed"> à recevoir</Text>
      </StatTile>)} />;
}

export function LoansCell(props: CellProps) {
  return <Tile<{ remaining_cents: number; count: number; label: string | null;
    next_due: { date: string; total_cents: number; label: string } | null }> {...props} render={(d) => (
    <StatTile icon="banknote" label={d.label ? `Emprunt ${d.label}` : "Emprunts"}
      meta={d.next_due ? `Prochaine échéance ${formatEuros(d.next_due.total_cents)} le ${formatDate(d.next_due.date)}${d.label ? "" : ` (${d.next_due.label})`}`
        : "Aucune échéance à venir"}>
      <MoneyText cents={d.remaining_cents} />
      <Text component="span" size="sm" c="dimmed"> restant dû</Text>
    </StatTile>)} />;
}

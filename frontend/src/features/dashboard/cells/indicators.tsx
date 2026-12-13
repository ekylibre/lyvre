// Cellules d'indicateurs (lot TB1) : mêmes tuiles que l'ancien tableau, une requête par tuile.
import type { ReactNode } from "react";
import { Anchor } from "@mantine/core";
import { AppLink } from "../../../app/navigation";
import { MoneyText } from "../../../components/Money";
import { BudgetCard } from "./BudgetCard";
import { CellSkeleton, StatTile } from "./StatTile";
import type { CellProps } from "./types";
import { useCell } from "./useCell";

type Cents = { cents: number };

/** Tuile alimentée par sa cellule : rien tant que les données manquent (squelette du cadre) ou si `data` est nul. */
export function Tile<T>({ cell, fyId, render }: CellProps & { render: (data: T) => ReactNode }) {
  const { data, error, isPending } = useCell<T>(cell, fyId);
  if (error) throw error;
  if (isPending) return <CellSkeleton />;
  return data?.data ? <>{render(data.data)}</> : null;
}

export function ResultCell(props: CellProps) {
  return <Tile<Cents> {...props} render={(d) => (
    <StatTile icon="chart-line" label="Résultat courant" meta="Exploitation et financier">
      <MoneyText cents={d.cents} c={d.cents >= 0 ? "var(--lv-lichen)" : "var(--lv-brique)"} />
    </StatTile>)} />;
}

export function OdooSalesCell(props: CellProps) {
  return <Tile<Cents> {...props} render={(d) => (
    <StatTile icon="store" label="Ventes de l'exercice" meta="Caisse et factures Odoo"><MoneyText cents={d.cents} /></StatTile>)} />;
}

export function MembersCell(props: CellProps) {
  return <Tile<{ count: number | null }> {...props} render={(d) => d.count === null ? null : (
    <StatTile icon="users" label="Adhésions" meta="Adhérents de l'exercice">{d.count}</StatTile>)} />;
}

export function StancerPayoutsCell(props: CellProps) {
  return <Tile<Cents> {...props} render={(d) => (
    <StatTile icon="banknote" label="Versements Stancer" meta="Reçus sur l'exercice"><MoneyText cents={d.cents} /></StatTile>)} />;
}

export function InvoicedCell(props: CellProps) {
  return <Tile<Cents> {...props} render={(d) => (
    <StatTile icon="file-text" label="Facturé" meta="Factures émises de l'exercice, HT, avoirs déduits"><MoneyText cents={d.cents} /></StatTile>)} />;
}

export function ReceivablesCell(props: CellProps) {
  return <Tile<Cents> {...props} render={(d) => (
    <StatTile icon="hand-coins" label="Encours clients" meta="Restant dû des factures émises">
      <Anchor component={AppLink} href="/sales/" underline="never" c="inherit"><MoneyText cents={d.cents} /></Anchor></StatTile>)} />;
}

export function OverdueCell(props: CellProps) {
  return <Tile<{ count: number; cents: number }> {...props} render={(d) => (
    <StatTile icon="file-clock" label="Factures échues" meta={`${d.count} facture(s) à relancer`}>
      <Anchor component={AppLink} href="/sales/?overdue=1" underline="never" c="inherit">
        <MoneyText cents={d.cents} c={d.cents ? "var(--lv-brique)" : undefined} /></Anchor></StatTile>)} />;
}

export function BudgetCell({ fyId }: CellProps) {
  return <BudgetCard fyId={fyId} />;
}

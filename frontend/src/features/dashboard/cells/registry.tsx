// Registre des cellules du tableau de bord (lot TB1) : type → composant. Le serveur est le catalogue (disponibilité,
// données) ; un type inconnu de l'écran (version plus récente du serveur) est ignoré (NFR-4).
import { Component, type ComponentType, type ReactNode } from "react";
import { Paper, Text } from "@mantine/core";
import { CalculatorCell } from "./calculator";
import { ChartBankCell, ChartMarginsCell, ChartResultCell, ChartSalesCell } from "./charts";
import { BankBalanceCell, LoansCell, PacAidsCell, StockCell, VatDueCell } from "./finance";
import {
  BudgetCell, InvoicedCell, MembersCell, OdooSalesCell, OverdueCell, ReceivablesCell, ResultCell, StancerPayoutsCell,
} from "./indicators";
import { AgendaWeekCell, DeliveriesTodoCell, TodoCell } from "./todo";
import type { CellProps, LayoutCell } from "./types";

export const CELLS: Record<string, ComponentType<CellProps>> = {
  todo: TodoCell,
  agenda_week: AgendaWeekCell,
  result: ResultCell,
  odoo_sales: OdooSalesCell,
  members: MembersCell,
  stancer_payouts: StancerPayoutsCell,
  invoiced: InvoicedCell,
  receivables: ReceivablesCell,
  overdue: OverdueCell,
  budget: BudgetCell,
  chart_result: ChartResultCell,
  chart_sales: ChartSalesCell,
  chart_bank: ChartBankCell,
  deliveries_todo: DeliveriesTodoCell,
  // lot TB3
  bank_balance: BankBalanceCell,
  vat_due: VatDueCell,
  stock: StockCell,
  pac_aids: PacAidsCell,
  loans: LoansCell,
  chart_margins: ChartMarginsCell,
  // lot TB4
  calculator: CalculatorCell,
};

/** Une cellule en erreur affiche son propre message : les autres continuent de s'afficher (NFR-1). */
export class CellBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <Paper p="md" h="100%" role="alert">
        <Text size="sm" c="dimmed">Données indisponibles pour le moment.</Text>
      </Paper>
    );
  }
}

export function DashboardGrid({ cells, fyId }: { cells: LayoutCell[]; fyId: number }) {
  return (
    <div className="lv-dashboard-grid">
      {cells.map((cell) => {
        const Cell = CELLS[cell.type];
        if (!Cell) return null;
        return (
          // Largeur selon la taille (S = ¼, M = ½, L = pleine largeur ; une colonne sous 768 px) : lyvre.css.
          <div key={cell.id} className="lv-cell" data-cell={cell.type} data-size={cell.size}>
            <CellBoundary><Cell cell={cell} fyId={fyId} /></CellBoundary>
          </div>
        );
      })}
    </div>
  );
}

// Registre des emprunts (F7a, claudedocs/design_emprunts.md).
export const LOANS_KEY = ["loans"];

export interface Option { value: string; label: string }
export interface AccountRef { id: number; code: string; label: string }
export interface Installment {
  position: number; due_date: string; principal_cents: number; interest_cents: number; insurance_cents: number;
  total_cents: number; remaining_cents: number;
}
export interface LoanItem {
  id: number; label: string; lender: string | null; number: string | null; principal_cents: number; rate_percent: number;
  period: string; period_label: string; duration_periods: number; start_date: string; first_due_date: string | null;
  deferral_periods: number; deferral_kind: string; method: string; insurance_rate_percent: number | null;
  insurance_cents: number | null; account: AccountRef; interest_account: AccountRef | null; insurance_account: AccountRef | null;
  schedule_source: "computed" | "bank" | "ekylibre"; schedule_source_label: string; notes: string | null;
  remaining_cents: number; next_due: { date: string; total_cents: number } | null; end_date: string | null;
  installments?: Installment[];
  totals?: { principal_cents: number; interest_cents: number; insurance_cents: number; total_cents: number };
}
export interface LoansMeta {
  periods: Option[]; methods: Option[]; deferrals: Option[];
  loan_accounts: Option[]; interest_accounts: Option[]; insurance_accounts: Option[];
}
export interface ReconciliationRow {
  account: AccountRef; loans: string[]; schedule_cents: number; ledger_cents: number; gap_cents: number;
}
export interface Reconciliation {
  fiscal_year: { id: number; label: string; end_date: string };
  capital: ReconciliationRow[]; interest: ReconciliationRow[];
}

// Registre des emprunts (F7a) : liste et rapprochement, fiche et import du tableau de la banque.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { renderWithProviders } from "../../test/render";
import LoansPage from "./LoansPage";
import LoanDetailPage from "./LoanDetailPage";
import type { LoanItem, LoansMeta } from "./types";

const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const account = { id: 1, code: "164", label: "Emprunts" };
const META: LoansMeta = { periods: [{ value: "month", label: "Mensuelle" }], methods: [{ value: "annuity", label: "Échéances constantes" }],
  deferrals: [{ value: "partial", label: "Partiel" }], loan_accounts: [{ value: "1", label: "164 — Emprunts" }],
  interest_accounts: [{ value: "2", label: "6611 — Intérêts" }], insurance_accounts: [] };
const LOAN: LoanItem = {
  id: 5, label: "Tracteur", lender: "Crédit Agricole", number: "P-12", principal_cents: 1_200_000, rate_percent: 3.6, period: "month",
  period_label: "Mensuelle", duration_periods: 2, start_date: "2025-01-15", first_due_date: null, deferral_periods: 0,
  deferral_kind: "partial", method: "annuity", insurance_rate_percent: null, insurance_cents: null, account,
  interest_account: { id: 2, code: "6611", label: "Intérêts" }, insurance_account: null, schedule_source: "computed",
  schedule_source_label: "Calculé", notes: null, remaining_cents: 600_000, next_due: { date: "2025-03-15", total_cents: 601_800 },
  end_date: "2025-03-15",
  installments: [
    { position: 1, due_date: "2025-02-15", principal_cents: 598_200, interest_cents: 3600, insurance_cents: 0, total_cents: 601_800, remaining_cents: 601_800 },
    { position: 2, due_date: "2025-03-15", principal_cents: 601_800, interest_cents: 1805, insurance_cents: 0, total_cents: 603_605, remaining_cents: 0 }],
  totals: { principal_cents: 1_200_000, interest_cents: 5405, insurance_cents: 0, total_cents: 1_205_405 },
};

afterEach(() => vi.restoreAllMocks());

describe("Emprunts", () => {
  it("liste les emprunts et signale l'écart du rapprochement", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((() => json({ items: [LOAN], meta: META, reconciliation: {
      fiscal_year: { id: 1, label: "2025", end_date: "2025-12-31" },
      capital: [{ account, loans: ["Tracteur"], schedule_cents: 0, ledger_cents: 601_800, gap_cents: 601_800 }],
      interest: [{ account: LOAN.interest_account, loans: ["Tracteur"], schedule_cents: 5405, ledger_cents: 5405, gap_cents: 0 }] } })) as typeof fetch);
    renderWithProviders(<LoansPage />);
    expect(await screen.findByRole("link", { name: "Tracteur" })).toHaveAttribute("href", "/loans/5");
    expect(screen.getByText("1 écart entre les tableaux et la comptabilité.")).toBeInTheDocument();
    expect(screen.getByText("Rapprochement 2025")).toBeInTheDocument();
  });

  it("vérifie le tableau de la banque avant de remplacer le tableau calculé", async () => {
    const calls: { url: string; body: Record<string, unknown> }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(((url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        calls.push({ url, body });
        return body.dry_run ? json({ count: 2, warnings: ["Capital du tableau 11999.00 € ; capital de la fiche 12000.00 €."],
          totals: { principal_cents: 1_199_900, interest_cents: 5400, insurance_cents: 0 } })
          : json({ item: { ...LOAN, schedule_source: "bank" }, warnings: [], notices: [] });
      }
      return json({ item: LOAN, meta: META });
    }) as typeof fetch);
    renderWithProviders(<Routes><Route path="/loans/:loan_id" element={<LoanDetailPage />} /></Routes>, { route: "/loans/5" });
    expect(await screen.findByText("Tableau d'amortissement")).toBeInTheDocument();
    expect(screen.getAllByText("Calculé").length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: "Importer le tableau de la banque" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Tableau de la banque"), "15/02/2025;5982;36");
    await userEvent.click(within(dialog).getByRole("button", { name: "Vérifier" }));
    expect(await within(dialog).findByText(/capital de la fiche 12000/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Remplacer le tableau (2 échéances)" }));
    expect(calls.map((c) => c.body.dry_run ?? false)).toEqual([true, false]);
    expect(calls[1].url).toBe("/api/v1/loans/5/bank-schedule");
  });
});

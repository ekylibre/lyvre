// Lot A : Balance — lignes du serveur (sous-totaux, total), cases des sous-totaux, tri contrôlé, contrôle.
import { afterEach, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import BalancePage from "./BalancePage";

const META = { fiscal_years: [{ value: "7", label: "2025" }], fiscal_year: { id: 7, label: "2025",
  start_date: "2025-01-01", end_date: "2025-12-31" }, previous: null, sort: "code", subtotals_applied: ["class", "group"] };

const line = (kind: string, key: string, code: string, label: string, debit: number, credit: number) => ({
  kind, key, code, label, account_id: kind === "account" ? 1 : null, debit_cents: debit, credit_cents: credit,
  balance_debit_cents: Math.max(debit - credit, 0), balance_credit_cents: Math.max(credit - debit, 0) });

const LINES = [
  line("account", "a:1", "401001", "Coop", 0, 1000), line("account", "a:2", "40109", "Négoce", 0, 500),
  line("group", "g:401", "401", "Total 401 — Fournisseurs", 0, 1500),
  line("class", "c:4", "4", "Total classe 4 — Comptes de tiers", 0, 1500),
  line("account", "a:3", "606", "Achats", 1500, 0), line("class", "c:6", "6", "Total classe 6", 1500, 0),
  line("total", "total", "", "Total général", 1500, 1500),
];

function mockApi(balanced = true) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((url: string) => Promise.resolve(new Response(JSON.stringify(
    String(url).startsWith("/api/v1/me/preferences") ? { preferences: {} } : {
      items: [], lines: LINES, meta: META,
      totals: { debit_cents: 1500, credit_cents: balanced ? 1500 : 1300, balance_debit_cents: 1500,
        balance_credit_cents: 1500, balanced, gaps: { movements: balanced ? 0 : 200, balances: 0 } },
    }), { status: 200 }))) as typeof fetch);
}

afterEach(() => vi.restoreAllMocks());

it("affiche les sous-totaux et le total général du serveur, sous-totaux demandés par défaut", async () => {
  const fetchMock = mockApi();
  renderWithProviders(<BalancePage />, { route: "/reports/balance" });
  const total = await screen.findByText("Total général");
  expect(total.closest("tr")).toHaveClass("lv-row-total");
  expect(screen.getByText("Total 401 — Fournisseurs").closest("tr")).toHaveClass("lv-row-subtotal");
  expect(screen.getByText("Total classe 4 — Comptes de tiers").closest("tr")).toHaveClass("lv-row-class");
  expect(String(fetchMock.mock.calls[0][0])).toBe("/api/v1/reports/balance?sort=code&subtotals=class%2Cgroup");
  expect(screen.getByRole("checkbox", { name: "par classe" })).toBeChecked();
  expect(screen.queryByText("Balance déséquilibrée")).not.toBeInTheDocument();
});

it("décocher un sous-total relance la requête ; trier ailleurs que sur Compte désactive les cases", async () => {
  const fetchMock = mockApi();
  renderWithProviders(<BalancePage />, { route: "/reports/balance" });
  await screen.findByText("Total général");
  await userEvent.click(screen.getByRole("checkbox", { name: "par compte à 3 chiffres" }));
  await waitFor(() => expect(fetchMock.mock.calls.map((c) => String(c[0])))
    .toContain("/api/v1/reports/balance?sort=code&subtotals=class"));
  await userEvent.click(within(screen.getAllByRole("row")[0]).getByText("Débit"));
  await waitFor(() => expect(fetchMock.mock.calls.map((c) => String(c[0])).some((u) => u.includes("sort=debit_cents")))
    .toBe(true));
  expect(screen.getByRole("checkbox", { name: "par classe" })).toBeDisabled();
});

it("signale une balance déséquilibrée", async () => {
  mockApi(false);
  renderWithProviders(<BalancePage />, { route: "/reports/balance" });
  expect(await screen.findByText("Balance déséquilibrée")).toBeInTheDocument();
  expect(screen.getByText(/Écart de 2,00/)).toBeInTheDocument();
});

it("le menu Exporter propose les quatre formats avec l'exercice et les réglages de l'écran", async () => {
  mockApi();
  renderWithProviders(<BalancePage />, { route: "/reports/balance?sort=-debit_cents" });
  await screen.findByText("Total général");
  await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
  const pdf = await screen.findByRole("menuitem", { name: "Télécharger « Balance » en PDF" });
  expect(pdf).toHaveAttribute("href", "/api/v1/reports/balance/export.pdf?fy_id=7&sort=-debit_cents&subtotals=class%2Cgroup");
  expect(screen.getByRole("menuitem", { name: "Télécharger « Balance » en CSV" }))
    .toHaveAttribute("href", "/api/v1/reports/balance/export.csv?fy_id=7&sort=-debit_cents&subtotals=class%2Cgroup");
  expect(screen.queryByRole("button", { name: "Imprimer" })).not.toBeInTheDocument();
});

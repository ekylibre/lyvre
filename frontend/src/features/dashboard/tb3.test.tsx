// Cellules du lot TB3 et réglages : affichage des valeurs, titre selon la période, réglage d'un compte choisi dans la
// liste de `GET /dashboard/settings-options`, transmis à la requête de la cellule.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import DashboardPage from "./DashboardPage";
import type { CatalogEntry, LayoutCell } from "./cells/types";

const json = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
const META = { fiscal_years: [{ value: "1", label: "2026" }], fiscal_year: { id: 1, label: "2026" }, previous: null };
const BANK = { label: "Compte", kind: "option", source: "bank_accounts", default: null } as const;
const CATALOG: CatalogEntry[] = [
  { key: "bank_balance", family: "indicators", label: "Solde bancaire", description: "", sizes: ["small", "medium"],
    default_size: "small", settings_schema: { bank_account_id: BANK }, link: null, since: "2026.12.5" },
  { key: "vat_due", family: "indicators", label: "TVA due", description: "", sizes: ["small"], default_size: "small",
    settings_schema: {}, link: null, since: "2026.12.5" },
  { key: "loans", family: "indicators", label: "Emprunts", description: "", sizes: ["small", "medium"], default_size: "medium",
    settings_schema: {}, link: null, since: "2026.12.5" },
  { key: "chart_result", family: "charts", label: "Résultat mensuel", description: "", sizes: ["medium", "large"],
    default_size: "large", settings_schema: { period: { label: "Période", kind: "choice", choices: [
      { value: "fy", label: "Exercice choisi" }, { value: "rolling12", label: "12 derniers mois" }] } }, link: null, since: null },
];
const DATA: Record<string, unknown> = {
  bank_balance: { cents: 47500, at: "2026-12-12", label: null, count: 2, bank_cents: 40000 },
  vat_due: { cents: -12000, declared_cents: -12000, pending_cents: 0, at: "2026-12-12" },
  loans: { remaining_cents: 900000, count: 1, label: null, next_due: { date: "2027-01-15", total_cents: 100000, label: "Tracteur" } },
  chart_result: { monthly: [{ month: "01/2026", produits: 1, charges: 1, net: 0 }] },
};

function mockApi(cells: LayoutCell[]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url === "/api/v1/dashboard/layout" && init?.method === "PUT") {
      return json({ layout: JSON.parse(String(init.body)).layout, is_default: false });
    }
    if (url.startsWith("/api/v1/dashboard/layout")) return json({ layout: { version: 1, cells }, is_default: false, catalog: CATALOG, meta: META });
    if (url.startsWith("/api/v1/dashboard/settings-options")) {
      return json({ bank_accounts: [{ value: "3", label: "CIC" }], loans: [], activities: [], campaigns: [], calculators: [] });
    }
    const match = url.match(/\/dashboard\/cells\/(\w+)/);
    if (match) {
      const data = match[1] === "bank_balance" && url.includes("bank_account_id=3")
        ? { cents: 7500, at: "2026-12-12", label: "CIC", count: 1, bank_cents: null } : DATA[match[1]];
      return json({ data, link: null });
    }
    return json({ items: [] });
  }) as typeof fetch);
}

const cell = (id: string, type: string, settings = {}): LayoutCell => ({ id, type, size: "small", settings });

afterEach(() => vi.restoreAllMocks());

describe("cellules du lot TB3", () => {
  it("affiche solde, crédit de TVA, emprunts et la période d'un graphique", async () => {
    mockApi([cell("a", "bank_balance"), cell("b", "vat_due"), cell("c", "loans"), cell("d", "chart_result", { period: "rolling12" })]);
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Trésorerie")).toBeInTheDocument();
    expect(screen.getByText(/2 compte\(s\), au 12\/12\/2026, relevés 400,00/)).toBeInTheDocument();
    expect(await screen.findByText("Crédit de TVA")).toBeInTheDocument();
    expect(await screen.findByText(/Prochaine échéance .* le 15\/01\/2027 \(Tracteur\)/)).toBeInTheDocument();
    expect(await screen.findByText("Résultat mensuel (12 derniers mois)")).toBeInTheDocument();
  });

  it("règle le compte d'une cellule, transmis à sa requête puis enregistré", async () => {
    const fetchMock = mockApi([cell("a", "bank_balance")]);
    renderWithProviders(<DashboardPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Modifier" }));
    await userEvent.click(screen.getByRole("button", { name: "Réglages de « Solde bancaire »" }));
    const dialog = await screen.findByRole("dialog", { name: "Réglages : Solde bancaire" });
    await userEvent.click(within(dialog).getByRole("combobox", { name: "Compte" }));
    await userEvent.click(await screen.findByRole("option", { name: "CIC" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer" }));
    expect(await screen.findByText("Solde CIC")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/cells/bank_balance?fy_id=1&bank_account_id=3"))).toBe(true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    const put = fetchMock.mock.calls.find(([u, i]) => String(u) === "/api/v1/dashboard/layout" && i?.method === "PUT");
    expect(JSON.parse(String(put?.[1]?.body)).layout.cells[0].settings).toEqual({ bank_account_id: 3 });
  });
});

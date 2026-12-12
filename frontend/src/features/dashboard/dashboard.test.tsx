// Tableau de bord paramétrable, lot TB1 : grille rendue depuis le tableau du serveur, une requête par cellule ; une
// cellule en erreur n'empêche pas les autres ; type inconnu ignoré ; cellule sans données masquée.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { renderWithProviders } from "../../test/render";
import DashboardPage from "./DashboardPage";

const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const META = { fiscal_years: [{ value: "1", label: "2026" }], fiscal_year: { id: 1, label: "2026" }, previous: null };
const cell = (id: string, type: string, size = "small") => ({ id, type, size, settings: {} });

function mockApi(cells: ReturnType<typeof cell>[], data: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith("/api/v1/dashboard/layout")) return json({ layout: { version: 1, cells }, is_default: true, catalog: [], meta: META });
    const match = url.match(/\/api\/v1\/dashboard\/cells\/(\w+)/);
    if (match) {
      const value = data[match[1]];
      return value === "error" ? json({ error: { code: "server_error", message: "Erreur" } }, 500) : json({ data: value ?? null, link: null });
    }
    return json({ items: [] });
  }) as typeof fetch);
}

afterEach(() => vi.restoreAllMocks());

describe("Tableau de bord par cellules", () => {
  it("rend les cellules du tableau dans l'ordre, une requête chacune", async () => {
    const fetchMock = mockApi([cell("a", "result"), cell("b", "invoiced"), cell("c", "chart_bank", "medium")], {
      result: { cents: 120000 }, invoiced: { cents: 50000 }, chart_bank: { monthly: [{ month: "01/2026", solde: 10 }] } });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Résultat courant")).toBeInTheDocument();
    expect(await screen.findByText("Facturé")).toBeInTheDocument();
    expect(await screen.findByText("Solde bancaire (fin de mois)")).toBeInTheDocument();
    const cells = fetchMock.mock.calls.map(([u]) => String(u)).filter((u) => u.includes("/dashboard/cells/"));
    expect(cells).toEqual(expect.arrayContaining(["/api/v1/dashboard/cells/result?fy_id=1",
      "/api/v1/dashboard/cells/invoiced?fy_id=1", "/api/v1/dashboard/cells/chart_bank?fy_id=1"]));
    const grid = document.querySelector(".lv-dashboard-grid")!;
    expect([...grid.querySelectorAll(".lv-cell")].map((n) => n.getAttribute("data-cell"))).toEqual(["result", "invoiced", "chart_bank"]);
    expect(grid.querySelector('[data-cell="chart_bank"]')).toHaveAttribute("data-size", "medium");
  });

  it("une cellule en erreur n'empêche pas les autres", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);   // erreur attendue, rapportée par React
    mockApi([cell("a", "result"), cell("b", "invoiced")], { result: "error", invoiced: { cents: 50000 } });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Facturé")).toBeInTheDocument();
    expect(await screen.findByText("Données indisponibles pour le moment.")).toBeInTheDocument();
    expect(screen.queryByText("Résultat courant")).not.toBeInTheDocument();
  });

  it("ignore un type inconnu et masque une cellule sans données", async () => {
    mockApi([cell("a", "future_cell"), cell("b", "overdue"), cell("c", "result")], { result: { cents: 0 } });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Résultat courant")).toBeInTheDocument();
    const grid = document.querySelector(".lv-dashboard-grid")!;
    expect(grid.querySelector('[data-cell="future_cell"]')).toBeNull();
    expect(screen.queryByText("Factures échues")).not.toBeInTheDocument();
  });

  it("sans exercice : invitation à en créer un", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((() => json({ layout: { version: 1, cells: [cell("a", "result")] },
      is_default: true, catalog: [], meta: { fiscal_years: [], fiscal_year: null, previous: null } })) as typeof fetch);
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText(/Aucun exercice/)).toBeInTheDocument();
  });
});

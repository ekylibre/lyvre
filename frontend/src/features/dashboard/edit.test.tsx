// Tableau de bord paramétrable, lot TB2 : mode « Modifier » (ajouter, retirer, déplacer, taille, Annuler sans trace,
// Enregistrer, Revenir au tableau par défaut) et fonctions du brouillon.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import DashboardPage from "./DashboardPage";
import { addCell, isNewer, moveCell, newCellId } from "./edit/draft";
import type { CatalogEntry, LayoutCell } from "./cells/types";

const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const META = { fiscal_years: [{ value: "1", label: "2026" }], fiscal_year: { id: 1, label: "2026" }, previous: null };
const cell = (id: string, type: string, size = "small"): LayoutCell => ({ id, type, size: size as LayoutCell["size"], settings: {} });
const entry = (key: string, label: string, sizes = ["small"], extra: Partial<CatalogEntry> = {}): CatalogEntry => ({
  key, family: "indicators", label, description: `Description ${label}`, sizes: sizes as CatalogEntry["sizes"],
  default_size: sizes[0] as CatalogEntry["default_size"], settings_schema: {}, link: null, since: null, ...extra });
const CATALOG = [entry("result", "Résultat courant", ["small", "medium"]), entry("invoiced", "Facturé"),
  entry("receivables", "Encours clients", ["small"], { since: "2026.12.5" }),
  entry("chart_bank", "Solde bancaire", ["medium", "large"], { family: "charts" })];
const DEFAULT = [cell("c1", "result"), cell("c2", "invoiced")];

function mockApi(cells: LayoutCell[] = [cell("a", "result"), cell("b", "invoiced"), cell("c", "chart_bank", "medium")]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url === "/api/v1/dashboard/layout" && method === "PUT") {
      return json({ layout: JSON.parse(String(init?.body)).layout, is_default: false });
    }
    if (url === "/api/v1/dashboard/layout" && method === "DELETE") return json({ layout: { version: 1, cells: DEFAULT }, is_default: true });
    if (url.startsWith("/api/v1/dashboard/layout")) return json({ layout: { version: 1, cells }, is_default: false, catalog: CATALOG, meta: META });
    if (url.includes("/dashboard/cells/")) return json({ data: { cents: 1000, monthly: [] }, link: null });
    return json({ items: [] });
  }) as typeof fetch);
}

const order = () => [...document.querySelectorAll(".lv-dashboard-grid .lv-cell")].map((n) => n.getAttribute("data-cell"));
const sent = (fetchMock: ReturnType<typeof mockApi>, method: string) =>
  fetchMock.mock.calls.filter(([u, i]) => String(u) === "/api/v1/dashboard/layout" && i?.method === method);

async function openEditor() {
  renderWithProviders(<DashboardPage />, { session: { ...TEST_SESSION, preferences: { changelog_seen: "2026.12.4" } } });
  await userEvent.click(await screen.findByRole("button", { name: "Modifier" }));
}

afterEach(() => vi.restoreAllMocks());

describe("brouillon du tableau", () => {
  it("déplace, ajoute avec un identifiant libre, compare les versions", () => {
    const cells = [cell("a", "x"), cell("b", "y"), cell("c", "z")];
    expect(moveCell(cells, 0, 2).map((c) => c.id)).toEqual(["b", "c", "a"]);
    expect(moveCell(cells, 0, 5)).toBe(cells);
    expect(newCellId([cell("c4", "x"), cell("c2", "y")])).toBe("c3");
    expect(addCell(cells, CATALOG[3]).at(-1)).toEqual({ id: "c4", type: "chart_bank", size: "medium", settings: {} });
    expect(isNewer("2026.12.5", "2026.12.4")).toBe(true);
    expect(isNewer("2026.12.4", "2026.12.10")).toBe(false);
    expect(isNewer(null, "2026.12.4")).toBe(false);
  });
});

describe("mode « Modifier »", () => {
  it("déplace par les flèches, change la taille, retire, puis enregistre", async () => {
    const fetchMock = mockApi();
    await openEditor();
    expect(order()).toEqual(["result", "invoiced", "chart_bank"]);
    await userEvent.click(screen.getByRole("button", { name: "Descendre « Résultat courant »" }));
    expect(order()).toEqual(["invoiced", "result", "chart_bank"]);
    expect(screen.getByRole("button", { name: "Monter « Facturé »" })).toBeDisabled();
    await userEvent.click(within(screen.getByRole("radiogroup", { name: "Taille de « Solde bancaire »" })).getByText("L"));
    await userEvent.click(screen.getByRole("button", { name: "Retirer « Facturé »" }));
    expect(order()).toEqual(["result", "chart_bank"]);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    const [put] = sent(fetchMock, "PUT");
    expect(JSON.parse(String(put[1]?.body)).layout.cells).toEqual([cell("a", "result"), cell("c", "chart_bank", "large")]);
    expect(await screen.findByRole("button", { name: "Modifier" })).toBeInTheDocument();
    expect(order()).toEqual(["result", "chart_bank"]);
  });

  it("ajoute une cellule du catalogue, avec la pastille « Nouveau »", async () => {
    mockApi();
    await openEditor();
    await userEvent.click(screen.getByRole("button", { name: "Ajouter une cellule" }));
    const drawer = await screen.findByRole("dialog", { name: "Ajouter une cellule" });
    expect(within(drawer).getByText("Indicateurs")).toBeInTheDocument();
    expect(within(drawer).getByText("Graphiques")).toBeInTheDocument();
    expect(within(drawer).getAllByText("Nouveau")).toHaveLength(1);         // Encours clients, apparue en 2026.12.5
    await userEvent.click(within(drawer).getByRole("button", { name: "Ajouter « Encours clients »" }));
    expect(order()).toEqual(["result", "invoiced", "chart_bank", "receivables"]);
  });

  it("Annuler ne laisse aucune trace", async () => {
    const fetchMock = mockApi();
    await openEditor();
    await userEvent.click(screen.getByRole("button", { name: "Retirer « Résultat courant »" }));
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    expect(order()).toEqual(["result", "invoiced", "chart_bank"]);
    expect(sent(fetchMock, "PUT")).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Modifier" })).toBeInTheDocument();
  });

  it("revient au tableau par défaut après confirmation", async () => {
    const fetchMock = mockApi();
    await openEditor();
    await userEvent.click(screen.getByRole("button", { name: "Revenir au tableau par défaut" }));
    const dialog = await screen.findByRole("dialog", { name: "Revenir au tableau par défaut ?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Revenir au tableau par défaut" }));
    expect(await screen.findByRole("button", { name: "Modifier" })).toBeInTheDocument();
    expect(sent(fetchMock, "DELETE")).toHaveLength(1);
    expect(order()).toEqual(["result", "invoiced"]);
  });

  it("le glisser-déposer se fait aussi au clavier", async () => {
    mockApi();
    await openEditor();
    const handle = screen.getByRole("button", { name: "Déplacer « Résultat courant »" });
    expect(handle).toHaveAttribute("aria-roledescription", "sortable");
    expect(document.getElementById(handle.getAttribute("aria-describedby")!)).toHaveTextContent(/appuyez sur Espace/);
  });
});

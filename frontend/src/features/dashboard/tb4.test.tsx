// Cellules calculettes (lot TB4) : affichage par état (résultat avec échéance, donnée manquante, première simulation),
// ajout depuis le tiroir par calculette, nom de la calculette dans la barre d'édition.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import DashboardPage from "./DashboardPage";
import type { CatalogEntry, LayoutCell } from "./cells/types";

const json = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
const META = { fiscal_years: [{ value: "1", label: "2026" }], fiscal_year: { id: 1, label: "2026" }, previous: null };
const CATALOG: CatalogEntry[] = [
  { key: "calculator", family: "calculators", label: "Calculette", description: "Résultat d'une calculette.",
    sizes: ["small", "medium"], default_size: "small", link: null, since: "2026.12.5",
    settings_schema: { code: { label: "Calculette", kind: "option", source: "calculators", default: null } } },
];
const TOOLS = [
  { value: "acompte-tva", label: "Acomptes de TVA du RSA", group: "TVA", kind: "A" },
  { value: "certiphyto", label: "Validité du Certiphyto", group: "Réglementaire", kind: "B" },
  { value: "calc-dose-semis", label: "Dose de semis", group: "Semis et plantation", kind: "C" },
];
const base = { group: "C", headline: [], due: null, tone: null, at: null, message: null };
const DATA: Record<string, unknown> = {
  certiphyto: { ...base, code: "certiphyto", title: "Validité du Certiphyto", group: "B", link: "/outils/certiphyto", status: "ok",
    headline: [{ label: "Valide jusqu'au", value: "01/02/2027" }, { label: "Renouveler à partir du", value: "01/11/2026" }],
    due: "2027-02-01", tone: "paille", at: "2026-12-10T09:00:00", simulated: true },
  "acompte-tva": { ...base, code: "acompte-tva", title: "Acomptes de TVA du RSA", group: "A", link: "/outils/acompte-tva",
    status: "missing", message: "TVA due l'année précédente : valeur obligatoire." },
  "calc-dose-semis": { ...base, code: "calc-dose-semis", title: "Dose de semis", link: "/outils/calc-dose-semis", status: "empty" },
};

function mockApi(cells: LayoutCell[]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith("/api/v1/dashboard/layout")) return json({ layout: { version: 1, cells }, is_default: false, catalog: CATALOG, meta: META });
    if (url.startsWith("/api/v1/dashboard/settings-options")) {
      return json({ bank_accounts: [], loans: [], activities: [], campaigns: [], calculators: TOOLS });
    }
    const code = new URL(url, "http://x").searchParams.get("code") ?? "";
    if (url.includes("/dashboard/cells/calculator")) return json({ data: DATA[code] ?? null, link: null });
    return json({ items: [] });
  }) as typeof fetch);
}

const calc = (id: string, code: string): LayoutCell => ({ id, type: "calculator", size: "small", settings: { code } });

afterEach(() => vi.restoreAllMocks());

describe("cellules calculettes", () => {
  it("affiche le résultat et son échéance, la donnée manquante et l'invitation au premier calcul", async () => {
    mockApi([calc("a", "certiphyto"), calc("b", "acompte-tva"), calc("c", "calc-dose-semis")]);
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("01/02/2027")).toBeInTheDocument();
    expect(screen.getByText("Échéance le 01/02/2027")).toBeInTheDocument();
    expect(screen.getByText("Dernière simulation du 10/12/2026")).toBeInTheDocument();
    expect(await screen.findByText("TVA due l'année précédente : valeur obligatoire.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Compléter" })).toHaveAttribute("href", "/outils/acompte-tva");
    expect(await screen.findByText("Aucune simulation enregistrée.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Faire un premier calcul" })).toHaveAttribute("href", "/outils/calc-dose-semis");
  });

  it("ajoute une calculette depuis le tiroir, nommée dans la barre d'édition", async () => {
    const fetchMock = mockApi([calc("a", "certiphyto")]);
    renderWithProviders(<DashboardPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Modifier" }));
    expect(await screen.findByRole("button", { name: "Retirer « Validité du Certiphyto »" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ajouter une cellule" }));
    const drawer = await screen.findByRole("dialog", { name: "Ajouter une cellule" });
    const vat = await within(drawer).findByRole("region", { name: "TVA" });
    expect(within(vat).getByText("Calculée sur vos données")).toBeInTheDocument();
    expect(within(drawer).getAllByText("déjà affichée")).toHaveLength(1);
    await userEvent.click(within(drawer).getByRole("button", { name: "Ajouter « Dose de semis »" }));
    expect(await screen.findByRole("button", { name: "Retirer « Dose de semis »" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/cells/calculator?fy_id=1&code=calc-dose-semis"))).toBe(true);
  });
});

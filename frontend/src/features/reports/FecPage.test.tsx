// Lot C : édition « Export FEC » — synthèse, choix des écritures, téléchargements.
import { afterEach, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import FecPage from "./FecPage";

const META = { fiscal_years: [{ value: "7", label: "2026" }], fiscal_year: { id: 7, label: "2026",
  start_date: "2026-01-01", end_date: "2026-12-31" }, previous: null };
const EXPORTS = [["txt", "FEC (.txt)"], ["xlsx", "Excel"], ["ods", "LibreOffice"], ["csv", "CSV"]]
  .map(([format, label]) => ({ format, label, url: `/api/v1/reports/fec/export.${format}?fy_id=7` }));

function mockApi(item: object) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((url: string) => Promise.resolve(new Response(JSON.stringify(
    String(url).startsWith("/api/v1/me/preferences") ? { preferences: {} } : { item, meta: META }),
  { status: 200 }))) as typeof fetch);
}

afterEach(() => vi.restoreAllMocks());

it("affiche la synthèse d'un FEC provisoire et ses téléchargements", async () => {
  const fetchMock = mockApi({ scope: "all", available: true, errors: [], warnings: [], problems: [],
    filename: "888807641FEC20261231_provisoire.txt", provisional: true, frozen: false, sha256: "x", drafts: 248,
    stats: { lines: 1179, entries: 248, total_debit_cents: 1234500, total_credit_cents: 1234500 }, exports: EXPORTS });
  renderWithProviders(<FecPage />, { route: "/reports/fec" });
  expect(await screen.findByText("Provisoire")).toBeInTheDocument();
  expect(screen.getByText(/248 brouillards numérotés provisoirement/)).toBeInTheDocument();
  expect(screen.getByText("1 179")).toBeInTheDocument();
  expect(screen.getByText("Relecture du fichier")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Télécharger le FEC 888807641FEC20261231_provisoire.txt" }))
    .toHaveAttribute("href", "/api/v1/reports/fec/export.txt?fy_id=7");
  await userEvent.click(screen.getByRole("button", { name: "Vue tableur" }));
  expect(await screen.findByRole("menuitem", { name: "Télécharger la vue tableur du FEC en Excel" }))
    .toHaveAttribute("href", "/api/v1/reports/fec/export.xlsx?fy_id=7");
  await userEvent.click(screen.getByRole("radio", { name: "Validées seulement" }));
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/api/v1/reports/fec?scope=validated"))).toBe(true);
});

it("explique pourquoi le FEC ne peut pas être produit", async () => {
  mockApi({ scope: "all", available: false, errors: ["SIREN de la structure manquant (Configuration › Structure)."],
    warnings: [], problems: [], exports: [] });
  renderWithProviders(<FecPage />, { route: "/reports/fec" });
  expect(await screen.findByText("Le FEC ne peut pas être produit")).toBeInTheDocument();
  expect(screen.getByText(/SIREN de la structure manquant/)).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: /Télécharger le FEC/ })).not.toBeInTheDocument();
});

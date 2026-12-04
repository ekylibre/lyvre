// Lot D : écran générique des éditions (journaux, balance âgée, immobilisations…) — document, filtres, exports.
import { afterEach, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { renderWithProviders } from "../../test/render";
import EditionPage from "./EditionPage";

const META = { fiscal_years: [{ value: "7", label: "2025" }], fiscal_year: { id: 7, label: "2025",
  start_date: "2025-01-01", end_date: "2025-12-31" }, previous: null,
  journals: [{ value: "3", label: "VE — Ventes" }] };
const row = (kind: string, cells: object) => ({ kind, indent: 0, cells });
const ITEM = {
  edition: "journaux", title: "Journaux", status: "PROVISOIRE", subtitle: null,
  blocks: [{ title: null,
    columns: [{ key: "date", title: "Date", kind: "date" }, { key: "label", title: "Libellé", kind: "text" },
      { key: "debit_cents", title: "Débit", kind: "money" }, { key: "credit_cents", title: "Crédit", kind: "money" }],
    sections: [
      { title: "VE   Ventes", rows: [row("row", { date: "2025-03-10", label: "Facture Dupont", debit_cents: 12000, credit_cents: 0 }),
        row("group", { label: "Total écriture F1", debit_cents: 12000, credit_cents: 12000 })],
      footer: [row("footer", { label: "Total journal VE", debit_cents: 12000, credit_cents: 12000 })] },
      { title: null, rows: [row("total", { label: "Total général", debit_cents: 12000, credit_cents: 12000 })], footer: [] },
    ] }],
};

function mockApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(((url: string) => Promise.resolve(new Response(JSON.stringify(
    String(url).startsWith("/api/v1/me/preferences") ? { preferences: {} } : { item: ITEM, meta: META }),
  { status: 200 }))) as typeof fetch);
}

afterEach(() => vi.restoreAllMocks());

function renderPage(route: string) {
  return renderWithProviders(<Routes><Route path="/reports/editions/:edition" element={<EditionPage />} /></Routes>, { route });
}

it("affiche le document de l'édition, ses bandeaux et ses totaux", async () => {
  mockApi();
  renderPage("/reports/editions/journaux");
  expect(await screen.findByText(/^VE\s+Ventes$/)).toBeInTheDocument();
  expect(screen.getByText("10/03/2025")).toBeInTheDocument();
  expect(screen.getByText("Total journal VE").closest("tr")).toHaveClass("lv-row-class");
  expect(screen.getByText("Total général").closest("tr")).toHaveClass("lv-row-total");
  expect(screen.getByText("PROVISOIRE")).toBeInTheDocument();
});

it("les filtres du journal passent à l'écran et aux exports", async () => {
  const fetchMock = mockApi();
  renderPage("/reports/editions/journaux?centralized=1");
  await screen.findByText(/^VE\s+Ventes$/);
  expect(fetchMock.mock.calls.some(([u]) => String(u) === "/api/v1/reports/journaux/view?centralized=1")).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
  expect(await screen.findByRole("menuitem", { name: "Télécharger « Journaux » en PDF" }))
    .toHaveAttribute("href", "/api/v1/reports/journaux/export.pdf?fy_id=7&centralized=1");
});

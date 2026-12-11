// Fiche d'une écriture rapprochée : « Défaire le rapprochement » (après confirmation), qui débloque la modification.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { Route, Routes } from "react-router";
import { renderWithProviders } from "../../test/render";
import EntryDetailPage from "./EntryDetailPage";

type Call = { method: string; url: string; body: any }; // eslint-disable-line @typescript-eslint/no-explicit-any
let calls: Call[];
let reconciled: boolean;
const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));

const entry = () => ({
  id: 7, reference: "BQ-2026-0007", fiscal_year: "2026", fiscal_year_id: 1, fiscal_year_closed: false, journal: "BQ — Banque",
  entry_date: "2026-03-01", description: "Prélèvement EDF", source: "MANUAL", source_ref: null, is_balanced: true,
  total_debit_cents: 5000, total_credit_cents: 5000, reconciled, editable: true, managed: false,
  validated: false, validation_number: null, validated_at: null, reversal: null, reverses: null, reversible: true,
  bank_transaction_ids: reconciled ? [42] : [],
  lines: [{ id: 1, account_id: 1, account_code: "512100", account_label: "Banque", label: "EDF", debit_cents: 0, credit_cents: 5000,
    project_id: null, project: null, reconciled }],
});

beforeEach(() => {
  calls = [];
  reconciled = true;
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    calls.push({ method: init.method ?? "GET", url, body: init.body ? JSON.parse(init.body as string) : undefined });
    if (url === "/api/v1/entries/7") return json(200, entry());
    if (url === "/api/v1/reconciliations/delete") {
      reconciled = false;
      return json(200, { results: [{ bank_transaction_id: 42, status: "ok", journal_line_id: 1 }], counters: {}, undo: null,
        notices: [{ level: "success", message: "1 rapprochement(s) défait(s)." }] });
    }
    return json(200, { items: [] });
  }) as typeof fetch);
});

afterEach(() => vi.restoreAllMocks());

describe("EntryDetailPage — défaire le rapprochement", () => {
  it("écriture rapprochée : modification bloquée, rapprochement défait après confirmation", async () => {
    renderWithProviders(<Routes><Route path="/entries/:entry_id" element={<EntryDetailPage />} /></Routes>, { route: "/entries/7" });
    expect(await screen.findByText("Rapprochée")).toBeTruthy();
    const edit = screen.getByRole("link", { name: "Modifier" });
    expect(edit).toHaveAttribute("title", "Défaire le rapprochement avant de modifier l'écriture.");

    await userEvent.click(screen.getByRole("button", { name: "Défaire le rapprochement" }));
    const dialog = await screen.findByRole("dialog", { name: "Défaire le rapprochement ?" });
    expect(within(dialog).getByText(/la transaction bancaire liée redevient à rapprocher/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Défaire" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST" && c.url === "/api/v1/reconciliations/delete")?.body)
      .toEqual({ bank_transaction_ids: [42] }));
    // Fiche rechargée : plus de badge ni d'action.
    await waitFor(() => expect(screen.queryByText("Rapprochée")).toBeNull());
    expect(screen.queryByRole("button", { name: "Défaire le rapprochement" })).toBeNull();
  });

  it("écriture non rapprochée : pas d'action", async () => {
    reconciled = false;
    renderWithProviders(<Routes><Route path="/entries/:entry_id" element={<EntryDetailPage />} /></Routes>, { route: "/entries/7" });
    expect(await screen.findByText("Brouillard")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Défaire le rapprochement" })).toBeNull();
  });
});

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { Route, Routes } from "react-router";
import { renderWithProviders } from "../../test/render";
import TransactionsPage from "./TransactionsPage";

const row = (id: number, label: string, extra: Record<string, unknown> = {}) => ({
  id, date: "2026-03-10", label, amount_cents: -5000, reconciled: true, is_reversed: false, attachment_status: null,
  category: "Énergie", entity: null, entity_id: null, raw_type: null, note: null, invoices: [], entry: null,
  new_entry_url: "", rule_tiers: false, ...extra,
});

type Call = { method: string; url: string; body: any }; // eslint-disable-line @typescript-eslint/no-explicit-any
let calls: Call[];
let reversedReconciled: unknown[];
const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));

beforeEach(() => {
  calls = [];
  reversedReconciled = [];
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    const method = init.method ?? "GET";
    calls.push({ method, url, body: init.body ? JSON.parse(init.body as string) : undefined });
    if (url === "/api/v1/bank-accounts/1") {
      return json(200, { item: { id: 1, label: "Crédit Agricole", kind: "bank", iban: null, qonto: null,
        account: { id: 5, code: "512", label: "Banque" } }, qonto_job: null, proposal_count: 0, reversed_reconciled: reversedReconciled,
        meta: { months: [], qonto: { available: false, message: null } } });
    }
    if (url.startsWith("/api/v1/bank-accounts/1/transactions")) {
      return json(200, { lights: { green: 1, orange: 2, red: 0 }, transactions: [
        row(1, "PRLV EDF", { rule_tiers: true, raw_type: "direct_debit", light: "orange", light_reasons: ["Tiers par défaut"],
          attachment_status: "missing" }),
        row(2, "CB DIVERS", { raw_type: "card", light: "green", light_reasons: ["Rapprochée"], attachment_status: "ok",
          category_display: { label: "Licences logicielles", source: "qonto" } }),
        row(3, "BZIIIT — EKYLIBRE-SIA-26", { amount_cents: 360000, reconciled: false, category: null, raw_type: "income",
          light: "orange", light_reasons: ["À rapprocher"], new_entry_url: "/entries/new?bt_id=3",
          sale_proposals: [{ id: 9, number: "F-2026-0001", client: "bziiit", due_date: "2026-08-20" }] }),
        row(4, "VIR ATELIER ACOMPTE 2", { amount_cents: -30000, reconciled: false, light: "orange",
          light_reasons: ["À rapprocher"], can_link_invoice: true })] });
    }
    if (url === "/api/v1/bank-transactions/4/open-invoices") {
      return json(200, { kind: "purchase", amount_cents: -30000, items: [
        { id: 12, number: "AT-77", entity: "Atelier", date: "2026-02-20", total_cents: 100000, remaining_cents: 70000,
          credit_note: false, same_entity: true, url: "/purchases/12" }] });
    }
    if (url === "/api/v1/purchases/12/payments") {
      return json(200, { notices: [{ level: "success", message: "Règlement passé et rapproché." }] });
    }
    if (url.startsWith("/api/v1/entities?")) return json(200, { results: [{ id: 7, name: "EDF", type: "FOURNISSEUR", email: null }] });
    if (url === "/api/v1/bank-transactions/1/entity") {
      return json(200, { item: row(1, "PRLV EDF", { rule_tiers: true, entity: "EDF", entity_id: 7 }),
        notices: [{ level: "success", message: "Transaction attribuée à EDF." }] });
    }
    if (url === "/api/v1/reconciliations/delete") {
      return json(200, { results: [{ bank_transaction_id: 2, status: "ok", journal_line_id: 40 }], counters: {}, undo: null,
        notices: [{ level: "success", message: "1 rapprochement(s) défait(s)." }] });
    }
    if (url === "/api/v1/sales/match") {
      return json(200, { items: [], notices: [{ level: "success", message: "Encaissement rapproché (1 facture(s))." }] });
    }
    return json(404, { error: { code: "not_found", message: "?" } });
  }) as typeof fetch);
});

afterEach(() => vi.restoreAllMocks());

describe("TransactionsPage — attribuer un tiers", () => {
  it("propose l'attribution aux seules transactions passées par une règle et l'envoie", async () => {
    renderWithProviders(<Routes><Route path="/bank-accounts/:ba_id/transactions" element={<TransactionsPage />} /></Routes>,
      { route: "/bank-accounts/1/transactions" });
    await screen.findByText("PRLV EDF");
    expect(screen.getByText("Tiers par défaut")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Attribuer le tiers" })).toHaveLength(1);

    await userEvent.click(screen.getByRole("button", { name: "Attribuer le tiers" }));
    const dialog = await screen.findByRole("dialog", { name: "Attribuer à un tiers" });
    await userEvent.click(within(dialog).getByRole("combobox", { name: "Tiers" }));
    await userEvent.click(await screen.findByRole("option", { name: "EDF" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Attribuer" }));

    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url === "/api/v1/bank-transactions/1/entity")).toBe(true));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ entity_id: 7 });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});

describe("TransactionsPage — encaisser une facture de vente", () => {
  it("propose la facture ouverte de même montant et l'encaisse par la transaction après confirmation", async () => {
    renderWithProviders(<Routes><Route path="/bank-accounts/:ba_id/transactions" element={<TransactionsPage />} /></Routes>,
      { route: "/bank-accounts/1/transactions" });
    await userEvent.click(await screen.findByRole("button", { name: "Encaisser F-2026-0001" }));
    const dialog = await screen.findByRole("dialog", { name: "Encaisser la facture F-2026-0001 ?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Encaisser" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url === "/api/v1/sales/match")).toBe(true));
    expect(calls.find((c) => c.url === "/api/v1/sales/match")?.body).toEqual(
      { bank_transaction_id: 3, allocations: [{ sale_id: 9, amount_cents: 360000 }] });
  });
});

describe("TransactionsPage — feux, icônes, actions (lot TX2)", () => {
  const render = (route = "/bank-accounts/1/transactions") =>
    renderWithProviders(<Routes><Route path="/bank-accounts/:ba_id/transactions" element={<TransactionsPage />} /></Routes>, { route });

  it("montre le feu, le type, la pièce et la catégorie Qonto par des icônes nommées", async () => {
    render();
    await screen.findByText("PRLV EDF");
    expect(screen.getByRole("img", { name: "À traiter : Tiers par défaut" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Prélèvement" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Paiement par carte" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Virement reçu" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Justificatif manquant" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Justificatif présent" })).toBeInTheDocument();
    expect(screen.getByText("Licences logicielles")).toBeInTheDocument();
    expect(screen.queryByText("direct_debit")).not.toBeInTheDocument();
  });

  it("filtre par feu avec la légende (second clic : retiré)", async () => {
    render();
    const orange = await screen.findByRole("button", { name: /À traiter\s*2/ });
    await userEvent.click(orange);
    await waitFor(() => expect(calls.some((c) => c.url.includes("light=orange"))).toBe(true));
    expect(screen.getByRole("button", { name: /À traiter/ })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /À traiter/ }));
    await waitFor(() => expect(screen.getByRole("button", { name: /À traiter/ })).toHaveAttribute("aria-pressed", "false"));
  });

  it("ancienne adresse « À rapprocher » : feu orange", async () => {
    render("/bank-accounts/1/transactions?filter=unreconciled");
    await screen.findByText("PRLV EDF");
    expect(calls.some((c) => c.url.includes("light=orange") && c.url.includes("status=all"))).toBe(true);
  });

  it("action principale visible, les autres dans le menu", async () => {
    render();
    await screen.findByRole("button", { name: "Encaisser F-2026-0001" });
    await userEvent.click(screen.getByRole("button", { name: "Autres actions — BZIIIT — EKYLIBRE-SIA-26" }));
    expect(await screen.findByRole("menuitem", { name: "Nouvelle écriture" })).toHaveAttribute("href", "/entries/new?bt_id=3");
    expect(screen.getByRole("menuitem", { name: "Rapprocher" })).toHaveAttribute("href", "/reconciliation/?bank_account_id=1");
  });
});

describe("TransactionsPage — rattacher une ligne à une facture existante", () => {
  it("liste les factures ouvertes, montre le restant après rattachement et règle la facture", async () => {
    renderWithProviders(<Routes><Route path="/bank-accounts/:ba_id/transactions" element={<TransactionsPage />} /></Routes>,
      { route: "/bank-accounts/1/transactions" });
    await userEvent.click(await screen.findByRole("button", { name: "Rattacher à une facture" }));
    const dialog = await screen.findByRole("dialog", { name: "Rattacher à une facture" });
    await userEvent.click(await within(dialog).findByRole("radio", { name: "Facture AT-77" }));
    expect(within(dialog).getByText(/Après rattachement, restant à régler/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Rattacher" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST" && c.url === "/api/v1/purchases/12/payments")?.body)
      .toEqual({ bank_transaction_ids: [4] }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});

describe("TransactionsPage — défaire un rapprochement", () => {
  const render = () => renderWithProviders(<Routes><Route path="/bank-accounts/:ba_id/transactions" element={<TransactionsPage />} /></Routes>,
    { route: "/bank-accounts/1/transactions" });

  it("propose l'action sur les transactions rapprochées et la confirme avant l'envoi", async () => {
    render();
    // CB DIVERS : rapprochée, sans autre action → action principale.
    await userEvent.click(await screen.findByRole("button", { name: "Défaire le rapprochement" }));
    const dialog = await screen.findByRole("dialog", { name: "Défaire le rapprochement ?" });
    expect(within(dialog).getByText(/L'écriture est conservée/)).toBeInTheDocument();
    expect(calls.some((c) => c.url === "/api/v1/reconciliations/delete")).toBe(false);
    await userEvent.click(within(dialog).getByRole("button", { name: "Défaire" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST" && c.url === "/api/v1/reconciliations/delete")?.body)
      .toEqual({ bank_transaction_ids: [2] }));
    // PRLV EDF (rapprochée, passée par une règle) : dans le menu « … ».
    await userEvent.click(screen.getByRole("button", { name: "Autres actions — PRLV EDF" }));
    expect(await screen.findByRole("menuitem", { name: "Défaire le rapprochement" })).toBeInTheDocument();
  });

  it("depuis le bandeau des transactions annulées par la banque encore rapprochées", async () => {
    reversedReconciled = [{ id: 2, date: "2026-03-10", label: "CB ANNULÉE", amount_cents: -5000,
      entry: { reference: "BQ-12", url: "/entries/12" } }];
    render();
    const alert = await screen.findByRole("alert");
    await userEvent.click(within(alert).getByRole("button", { name: "Défaire le rapprochement" }));
    const dialog = await screen.findByRole("dialog", { name: "Défaire le rapprochement ?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Défaire" }));
    await waitFor(() => expect(calls.find((c) => c.url === "/api/v1/reconciliations/delete")?.body)
      .toEqual({ bank_transaction_ids: [2] }));
  });
});

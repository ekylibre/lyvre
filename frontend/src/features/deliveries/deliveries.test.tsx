// Livraisons, lot L1 : saisie d'un bon (reprise du dernier bon du client, Entrée ajoute une ligne, enregistrer et valider),
// facturation avec découpage par mois proposé (409 split_required).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { Route, Routes } from "react-router";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import type { Session } from "../../api/session";
import DeliveryNoteFormPage from "./DeliveryNoteFormPage";
import ToInvoicePage from "./ToInvoicePage";
import DeliveryNotesPage from "./DeliveryNotesPage";
import { AttentionCard } from "../dashboard/cells/AttentionCard";
import CustomerOrderDetailPage from "./CustomerOrderDetailPage";
import SaleFormPage from "../sales/SaleFormPage";
import RecurringFormPage from "../sales/RecurringFormPage";
import { previousMonth, type DeliveryNoteDetail, type OrderDetail, type ToInvoiceGroup } from "./types";

type Call = { method: string; url: string; body: any }; // eslint-disable-line @typescript-eslint/no-explicit-any
let calls: Call[];
const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));
const WRITER: Session = { ...TEST_SESSION, role: "treasurer", permissions: { write: true, instance_admin: false } };

const OPTIONS = {
  clients: [{ value: "4", label: "Magasin Riom", address: { address_line1: "Quai 3", address_line2: null, postal_code: "63200", city: "Riom" } }],
  products: [{ value: "9", label: "Yaourt nature", unit: "pot", price: "0,80", description: "" }],
  units: ["kg", "pot"], modes: [{ value: "own", label: "Par nos soins" }, { value: "carrier", label: "Par un transporteur" }], today: "2026-12-02",
};

function note(fields: Partial<DeliveryNoteDetail> = {}): DeliveryNoteDetail {
  return {
    id: 3, number: "BL-2026-0007", status: "delivered", status_label: "Livré", delivered_on: "2026-11-28", client: { id: 4, name: "Magasin Riom" },
    lines_count: 1, estimated_cents: 1920, missing_prices: 0, customer_reference: "", invoice: null, source: "app", mode: "own",
    mode_label: "Par nos soins", carrier_name: "", note: "", show_prices: false,
    address: { address_line1: "Quai 3", address_line2: null, postal_code: "63200", city: "Riom" }, canceled_reason: null, copied_from_id: null,
    lines: [{ id: 1, product_id: "9", label: "Yaourt nature", description: "", quantity: "24", unit: "pot", unit_price: "", catalog_price: "0,80" }],
    deliver_problems: [], pdf_url: "/api/v1/delivery-notes/3/pdf", recipients: [], emails: [], ...fields,
  };
}

const SALE_OPTIONS = {
  clients: [{ value: "4", label: "Magasin Riom", vat_regime: "fr", vat_number: "" }], vat_regimes: [],
  products: [{ value: "9", label: "Yaourt nature", account: "701", rate: "5,5", price: "0,80", unit: "pot", description: "", nature: "goods" }],
  sale_accounts: [{ value: "701", label: "701 — Ventes" }], default_account: "701", projects: [], units: ["pot"],
  operation_types: [{ value: "goods", label: "Livraison de biens" }], vat_mode: "none", vat_liable: false, payment_terms_days: 30, qonto: false,
};

const ORDER: OrderDetail = {
  id: 12, number: "C-2026-0003", status: "partially_delivered", status_label: "Livrée en partie",
  client: { id: 4, name: "Magasin Riom", address_line1: "2 av X", address_line2: null, postal_code: "63200", city: "Riom" },
  issue_date: "2026-11-25", requested_date: "2026-11-28", late: true, purchase_order: "CMD-77", untaxed_cents: 7500, total_cents: 7500,
  lines_count: 1, lines: [{ id: 5, product_id: "9", label: "Yaourt nature", description: "", quantity: "100", unit: "pot", unit_price: "0,75",
    untaxed_cents: 7500, ordered: "100", delivered: "60", remaining: "40", remaining_milli: 40000 }],
  header: "", terms: "", footer: "", vat_mode: "none", closed_reason: null, delivery_address: null, quote: null,
  notes: [note({ id: 3, order: { id: 12, number: "C-2026-0003" } })], confirm_problems: [], recipients: ["achat@magasin.example"],
  pdf_url: "/api/v1/sales/12/pdf",
};

const GROUPS: ToInvoiceGroup[] = [{ client: { id: 4, name: "Magasin Riom" }, estimated_cents: 3840, missing_prices: 0, oldest: "2026-10-30",
  age_days: 33, notes: [note({ id: 3, delivered_on: "2026-10-30" }), note({ id: 4, number: "BL-2026-0011", delivered_on: "2026-11-03" })] }];

beforeEach(() => {
  calls = [];
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    const method = init.method ?? "GET";
    const body = init.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ method, url, body });
    if (url === "/api/v1/delivery-notes/form-options") return json(200, OPTIONS);
    if (url === "/api/v1/delivery-notes/last?entity_id=4") return json(200, { item: note() });
    if (url === "/api/v1/delivery-notes" && method === "POST") return json(201, { item: note({ id: 8, status: "draft", number: null }), notices: [] });
    if (url === "/api/v1/delivery-notes/8/deliver") return json(200, { item: note({ id: 8 }), notices: [] });
    if (url === "/api/v1/delivery-notes/to-invoice") return json(200, { items: GROUPS, meta: { group_modes: [{ value: "auto", label: "Automatique" }],
      stale: { count: 1, estimated_cents: 1920 } } });
    if (url === "/api/v1/delivery-notes/invoice" && body.ids.length > 1) return json(409, { error: { code: "split_required",
      message: "Plusieurs mois", split: [{ month: "2026-10", ids: [3] }, { month: "2026-11", ids: [4] }] } });
    if (url === "/api/v1/delivery-notes/invoice") return json(201, { item: { id: 21, total_cents: 1920 }, notices: [] });
    if (url === "/api/v1/sales/form-options") return json(200, SALE_OPTIONS);
    if (url === "/api/v1/delivery-notes") return json(200, { items: [note()], meta: { statuses: [], clients: [], months: [], drafts: 0,
      stale: { count: 2, estimated_cents: 3840 } } });
    if (url === "/api/v1/recurrences" && method === "POST") return json(201, { item: { id: 2 }, notices: [] });
    if (url === "/api/v1/customer-orders" && method === "POST") return json(201, { item: { ...ORDER, id: 30, status: "draft", number: null }, notices: [] });
    if (url === "/api/v1/customer-orders/to-deliver?entity_id=4") return json(200, { items: [] });
    if (url === "/api/v1/customer-orders/12") return json(200, { item: ORDER });
    if (url === "/api/v1/customer-orders/12/prepare-delivery") return json(201, { item: { id: 40 }, notices: [] });
    return json(404, { error: { code: "not_found", message: "?" } });
  }) as typeof fetch);
});
afterEach(() => vi.restoreAllMocks());

describe("types", () => {
  it("mois précédent", () => {
    expect(previousMonth(new Date(2026, 0, 15))).toBe("2025-12");
    expect(previousMonth(new Date(2026, 11, 2))).toBe("2026-11");
  });
});

describe("saisie d'un bon", () => {
  it("reprend le dernier bon du client, ajoute une ligne avec Entrée, enregistre et valide", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Routes><Route path="/delivery-notes/new" element={<DeliveryNoteFormPage />} /></Routes>,
      { route: "/delivery-notes/new", session: WRITER });
    await user.click(await screen.findByRole("combobox", { name: "Client" }));
    await user.click(await screen.findByRole("option", { name: "Magasin Riom" }));
    expect(screen.getByText(/Livré à : Quai 3, 63200 Riom/)).toBeTruthy();
    await user.click(await screen.findByRole("button", { name: "Reprendre le dernier bon" }));
    expect((screen.getByLabelText("Quantité (ligne 1)") as HTMLInputElement).value).toBe("24");
    await user.type(screen.getByLabelText("Quantité (ligne 1)"), "{Enter}");
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("Quantité (ligne 2)")));
    await user.type(screen.getByLabelText("Désignation (ligne 2)"), "Beurre");
    await user.type(screen.getByLabelText("Quantité (ligne 2)"), "3");
    await user.click(screen.getByRole("button", { name: "Enregistrer et valider" }));
    await waitFor(() => expect(calls.some((c) => c.url === "/api/v1/delivery-notes/8/deliver")).toBe(true));
    expect(calls.find((c) => c.url === "/api/v1/delivery-notes" && c.method === "POST")?.body).toMatchObject({
      entity_id: "4", delivered_on: "2026-12-02", lines: [{ product_id: "9", quantity: "24" }, { label: "Beurre", quantity: "3" }] });
  });
});

describe("à facturer", () => {
  it("bons de deux mois : une facture par mois proposée", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Routes><Route path="/delivery-notes/to-invoice" element={<ToInvoicePage />} /></Routes>,
      { route: "/delivery-notes/to-invoice", session: WRITER });
    expect(await screen.findByText("depuis 33 jours")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Facturer (2)" }));
    const october = await screen.findByRole("button", { name: /octobre 2026 \(1 bon\)/ });
    await user.click(october);
    await waitFor(() => expect(calls.filter((c) => c.url === "/api/v1/delivery-notes/invoice").at(-1)?.body).toEqual({ ids: [3], group: "auto" }));
  });
});

describe("commandes clients", () => {
  it("saisie d'une commande : date souhaitée, enregistrée par l'API des commandes", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Routes><Route path="/customer-orders/new" element={<SaleFormPage />} /></Routes>,
      { route: "/customer-orders/new", session: WRITER });
    expect(await screen.findByText("Nouvelle commande client")).toBeTruthy();
    expect(screen.queryByLabelText("Échéance")).toBeNull();
    await user.click(screen.getByRole("combobox", { name: "Client" }));
    await user.click(await screen.findByRole("option", { name: "Magasin Riom" }));
    await user.type(screen.getByLabelText("Livraison souhaitée"), "2026-12-10");
    await user.click(screen.getByRole("combobox", { name: "Produit (ligne 1)" }));
    await user.click(await screen.findByRole("option", { name: "Yaourt nature" }));
    await user.click(screen.getByRole("button", { name: "Enregistrer le brouillon" }));
    await waitFor(() => expect(calls.find((c) => c.url === "/api/v1/customer-orders" && c.method === "POST")?.body).toMatchObject({
      entity_id: "4", requested_date: "2026-12-10", operation_type: "goods", lines: [{ product_id: "9", label: "Yaourt nature" }] }));
  });

  it("fiche : reste à livrer et préparer la livraison", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Routes><Route path="/customer-orders/:sale_id" element={<CustomerOrderDetailPage />} /></Routes>,
      { route: "/customer-orders/12", session: WRITER });
    expect(await screen.findByText("Livrée en partie")).toBeTruthy();
    expect(screen.getByText("en retard")).toBeTruthy();
    expect(screen.getByText("40")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Annuler" })).toBeNull();  // déjà livrée en partie : on la solde
    await user.click(screen.getByRole("button", { name: "Préparer la livraison" }));
    await waitFor(() => expect(calls.some((c) => c.url === "/api/v1/customer-orders/12/prepare-delivery" && c.method === "POST")).toBe(true));
  });
});

describe("commandes permanentes", () => {
  it("hebdomadaire par défaut, jour de livraison, enregistrée comme commande", async () => {
    const user = userEvent.setup();
    renderWithProviders(<Routes><Route path="/customer-orders/recurring/new" element={<RecurringFormPage />} /></Routes>,
      { route: "/customer-orders/recurring/new", session: WRITER });
    expect(await screen.findByText("Nouvelle commande permanente")).toBeTruthy();
    expect((screen.getByRole("combobox", { name: "Périodicité" }) as HTMLInputElement).value).toBe("Hebdomadaire");
    expect(screen.queryByText("Émettre avec Qonto")).toBeNull();
    await user.type(screen.getByRole("textbox", { name: /^Libellé/ }), "Magasin — mardi");
    await user.click(screen.getByRole("combobox", { name: "Client" }));
    await user.click(await screen.findByRole("option", { name: "Magasin Riom" }));
    await user.click(screen.getByRole("combobox", { name: "Jour de livraison" }));
    await user.click(await screen.findByRole("option", { name: "Mardi" }));
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(calls.find((c) => c.url === "/api/v1/recurrences" && c.method === "POST")?.body).toMatchObject({
      target_kind: "order", frequency: "weekly", weekday: "1", entity_id: "4", operation_type: "goods" }));
  });
});

describe("lot L4", () => {
  it("livreur : ni « À facturer » ni facturation", async () => {
    const DRIVER: Session = { ...TEST_SESSION, role: "delivery", permissions: { write: true, instance_admin: false, scope: "delivery" } };
    renderWithProviders(<Routes><Route path="/delivery-notes/" element={<DeliveryNotesPage />} /></Routes>,
      { route: "/delivery-notes/", session: DRIVER });
    expect(await screen.findByText("BL-2026-0007")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Nouveau bon" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "À facturer" })).toBeNull();
    expect(screen.queryByText(/non facturés/)).toBeNull();
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });

  it("tableau de bord : bons non facturés depuis plus de 30 jours", async () => {
    renderWithProviders(<AttentionCard drafts={0} overdue={null} deliveries={{ count: 3, estimated_cents: 12000 }} />, { session: WRITER });
    expect(await screen.findByText("3 bon(s) de livraison non facturé(s) depuis plus de 30 jours")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Facturer" }).getAttribute("href")).toBe("/delivery-notes/to-invoice");
  });
});

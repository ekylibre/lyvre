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
import { previousMonth, type DeliveryNoteDetail, type ToInvoiceGroup } from "./types";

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
    deliver_problems: [], pdf_url: "/api/v1/delivery-notes/3/pdf", ...fields,
  };
}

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

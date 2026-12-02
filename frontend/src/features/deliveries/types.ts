// Livraisons clients, lot L1 (claudedocs/design_livraisons.md) : bons de livraison (API /api/v1/delivery-notes).
import type { Tone } from "../../components/StatusBadge";
import type { Option } from "../purchases/types";

export const DELIVERIES_KEY = ["delivery-notes"];

/** État lu : « En facturation » / « Facturé » d'après la facture liée (brouillon / émise). */
export type DeliveryStatus = "draft" | "delivered" | "invoicing" | "invoiced" | "canceled";

export const DELIVERY_TONES: Record<DeliveryStatus, Tone> = {
  draft: "todo", delivered: "info", invoicing: "neutral", invoiced: "ok", canceled: "neutral",
};

export interface Address { name?: string; address_line1: string | null; address_line2: string | null; postal_code: string | null; city: string | null }

export interface DeliveryNoteRow {
  id: number; number: string | null; status: DeliveryStatus; status_label: string; delivered_on: string;
  client: { id: number; name: string }; lines_count: number; estimated_cents: number; missing_prices: number;
  customer_reference: string; invoice: { id: number; number: string | null; status: string } | null; source: string;
}

export interface DeliveryLineRow {
  product_id: string; label: string; description: string; quantity: string; unit: string; unit_price: string;
}

export interface DeliveryNoteDetail extends DeliveryNoteRow {
  mode: "own" | "carrier"; mode_label: string; carrier_name: string; note: string; show_prices: boolean; address: Address;
  canceled_reason: string | null; copied_from_id: number | null;
  lines: (DeliveryLineRow & { id: number; catalog_price: string })[];
  deliver_problems: string[]; pdf_url: string;
}

export interface DeliveryProductOption extends Option { unit: string; price: string; description: string }

export interface DeliveryFormOptions {
  clients: (Option & { address: Address })[]; products: DeliveryProductOption[]; units: string[]; modes: Option[]; today: string;
}

export interface StaleSummary { count: number; estimated_cents: number }

export interface ToInvoiceGroup {
  client: { id: number; name: string }; estimated_cents: number; missing_prices: number; oldest: string; age_days: number;
  notes: DeliveryNoteRow[];
}

export const EMPTY_LINE: DeliveryLineRow = { product_id: "", label: "", description: "", quantity: "", unit: "", unit_price: "" };

export const formatAddress = (a: Address | null | undefined) =>
  a ? [a.address_line1, a.address_line2, [a.postal_code, a.city].filter(Boolean).join(" ")].filter(Boolean).join(", ") : "";

/** Mois précédent au format AAAA-MM (« Facturer le mois »). */
export function previousMonth(today = new Date()): string {
  const d = new Date(today.getFullYear(), today.getMonth() - 1, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

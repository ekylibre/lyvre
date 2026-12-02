import type { IntegrationState } from "../../components/IntegrationNotice";
import type { AgentOrigin } from "../../components/OriginBadge";

export interface Entity {
  id: number; name: string; entity_type: string; email: string | null; account_code: string | null;
  is_member: boolean; is_benevole: boolean; notes: string | null;
  default_product_id: number | null; default_product: string | null;
  vat_number: string | null; siret: string | null; iban: string | null;
  /** Régime TVA (lot T2) : France, Union européenne (autoliquidation), hors UE. */
  vat_regime?: VatRegime;
  /** SIREN : début du SIRET, ou seul ; activité (code NAF sans point). */
  siren: string | null; naf_code: string | null; naf_nomenclature: string | null;
  address_line1: string | null; address_line2: string | null; postal_code: string | null; city: string | null;
  country: string | null; person_kind: "individual" | "company" | null;
  /** Lot L1 : adresse de livraison facultative (vide : l'adresse principale). */
  delivery_line1?: string | null; delivery_line2?: string | null; delivery_postal_code?: string | null; delivery_city?: string | null;
  last_helloasso_membership: string | null; last_pos_membership: string | null; transactions: number;
  /** Lot AK3 : créé par une clé d'API, à vérifier. */
  origin?: AgentOrigin | null;
}

export interface Option { value: string; label: string }

export type VatRegime = "fr" | "eu" | "world";
/** Régimes TVA d'un tiers, dans l'ordre de `data/vat_codes.json`. */
export const VAT_REGIMES: Option[] = [
  { value: "fr", label: "France" }, { value: "eu", label: "Union européenne" }, { value: "world", label: "Hors Union européenne" },
  { value: "fr_rc", label: "Non établi en France, TVA due par l'acheteur (art. 283-1)" },
];

export interface EntitiesMeta {
  types: Option[];
  products: Option[];
  integrations: Record<"helloasso" | "odoo" | "smtp", IntegrationState>;
}

export const TIERS_KEY = ["tiers"];

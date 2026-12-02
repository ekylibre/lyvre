// Ventes › Livraisons › Bons de livraison (/delivery-notes/) : liste (état, client, mois, recherche), sélection de
// bons livrés d'un même client → « Facturer » (facture brouillon ; une facture par mois civil, sinon découpage proposé).
import { useState } from "react";
import { Alert, Anchor, Button, Group, Select, Text } from "@mantine/core";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../../api/client";
import { showNotices, useList, type Notice } from "../../api/resources";
import { useCan } from "../../api/session";
import { Can } from "../../components/Can";
import { DataGrid, type GridColumn } from "../../components/DataGrid";
import { FilterBar, SearchInput, useUrlParams } from "../../components/FilterBar";
import { MoneyText } from "../../components/Money";
import { MonthSelect, type MonthOption } from "../../components/MonthSelect";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import type { Option } from "../purchases/types";
import { SALES_KEY } from "../sales/types";
import { DELIVERIES_KEY, DELIVERY_TONES, type DeliveryNoteRow, type StaleSummary } from "./types";

const FILTERS = { q: "", status: "", entity_id: "", month: "" };
interface Meta { statuses: Option[]; clients: Option[]; months: MonthOption[]; drafts: number; stale: StaleSummary }
export type Split = { month: string; ids: number[] }[];

const monthLabel = (m: string) => new Date(`${m}-01T00:00:00`).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });

/** Facture des bons ; renvoie le découpage par mois si le serveur le demande (409 `split_required`). */
export function useInvoiceNotes() {
  const client = useQueryClient();
  const goTo = useGoTo();
  const [pending, setPending] = useState(false);
  const [split, setSplit] = useState<Split | null>(null);
  const run = async (ids: number[], group = "auto") => {
    setPending(true);
    try {
      const r = await api.post<{ item: { id: number }; notices: Notice[] }>("/api/v1/delivery-notes/invoice", { ids, group });
      showNotices(r.notices);
      setSplit(null);
      void client.invalidateQueries({ queryKey: DELIVERIES_KEY });
      void client.invalidateQueries({ queryKey: SALES_KEY });
      goTo(`/sales/${r.item.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.code === "split_required") setSplit(e.details.split as Split);
      else showNotices([{ level: "danger", message: e instanceof Error ? e.message : "Erreur inattendue." }]);
    } finally {
      setPending(false);
    }
  };
  const splitAlert = split && (
    <Alert color="paille" mb="md" title="Une facture par mois" withCloseButton onClose={() => setSplit(null)}>
      <Text size="sm" mb="xs">Une facture récapitulative ne porte que sur les livraisons d'un même mois civil. Facturez chaque mois :</Text>
      <Group gap="xs">{split.map((s) => <Button key={s.month} size="compact-sm" loading={pending} onClick={() => void run(s.ids)}>
        {monthLabel(s.month)} ({s.ids.length} bon{s.ids.length > 1 ? "s" : ""})</Button>)}</Group>
    </Alert>
  );
  return { run, pending, splitAlert };
}

export default function DeliveryNotesPage() {
  const driver = useCan().deliveryOnly;  // livreur (lot L4) : ni facturation, ni « À facturer »
  const [params, setParams] = useUrlParams(FILTERS);
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  const { data, isFetching } = useList<DeliveryNoteRow, Meta>(DELIVERIES_KEY, `/api/v1/delivery-notes${query ? `?${query}` : ""}`);
  const [selected, setSelected] = useState<DeliveryNoteRow[]>([]);
  const invoice = useInvoiceNotes();
  const meta = data?.meta;
  const billable = selected.filter((n) => n.status === "delivered");
  const sameClient = new Set(billable.map((n) => n.client.id)).size === 1;

  const columns: GridColumn<DeliveryNoteRow>[] = [
    { accessor: "delivered_on", title: "Livré le", hideable: false, render: (n) => <span className="lv-num">{formatDate(n.delivered_on)}</span> },
    { accessor: "number", title: "Numéro", hideable: false, render: (n) =>
      <Anchor component={AppLink} href={`/delivery-notes/${n.id}`} size="sm" className="lv-num">{n.number ?? "brouillon"}</Anchor> },
    { accessor: "client", title: "Client", render: (n) => <Anchor component={AppLink} href={`/entities/${n.client.id}`} size="sm">{n.client.name}</Anchor> },
    { accessor: "lines_count", title: "Lignes", textAlign: "right", render: (n) => <span className="lv-num">{n.lines_count}</span> },
    { accessor: "estimated_cents", title: "HT estimé", textAlign: "right", render: (n) => <Group gap={4} justify="flex-end" wrap="nowrap">
      <MoneyText cents={n.estimated_cents} size="sm" />
      {n.missing_prices > 0 && <Text size="xs" c="var(--lv-brique)" title="Lignes sans prix (ni sur le bon, ni au catalogue)">+{n.missing_prices} sans prix</Text>}</Group> },
    { accessor: "status", title: "État", render: (n) => <StatusBadge tone={DELIVERY_TONES[n.status]}>{n.status_label}</StatusBadge> },
    { accessor: "invoice", title: "Facture", render: (n) => n.invoice
      ? <Anchor component={AppLink} href={`/sales/${n.invoice.id}`} size="sm" className="lv-num">{n.invoice.number ?? "brouillon"}</Anchor> : null },
    { accessor: "customer_reference", title: "Réf. client", render: (n) => <Text size="sm" c="dimmed">{n.customer_reference}</Text> },
  ];

  return (
    <>
      <PageHeader title="Bons de livraison" description="Ce qui part chez le client, sans prix obligatoire : numéroté à la validation, facturé ensuite (un ou plusieurs bons d'un même mois par facture)."
        actions={<>
          {!driver && <Button variant="default" component={AppLink} href="/delivery-notes/to-invoice">À facturer</Button>}
          <Can><Button component={AppLink} href="/delivery-notes/new">Nouveau bon</Button></Can></>} />
      {!driver && meta && meta.stale.count > 0 && (
        <Alert color="paille" mb="md">
          {meta.stale.count} bon(s) livré(s) depuis plus de 30 jours ne sont pas facturés (<MoneyText cents={meta.stale.estimated_cents} size="sm" /> HT estimés).{" "}
          <Anchor component={AppLink} href="/delivery-notes/to-invoice" size="sm">Les facturer</Anchor>
        </Alert>
      )}
      {invoice.splitAlert}
      <FilterBar>
        <SearchInput value={params.q} onChange={(q) => setParams({ q })} placeholder="Numéro, client, référence…" />
        <Select label="État" placeholder="Tous" clearable data={meta?.statuses ?? []} value={params.status || null}
          onChange={(status) => setParams({ status: status ?? "" })} w={170} />
        <Select label="Client" placeholder="Tous" clearable searchable data={meta?.clients ?? []} value={params.entity_id || null}
          onChange={(entity_id) => setParams({ entity_id: entity_id ?? "" })} w={220} />
        <MonthSelect value={params.month} onChange={(month) => setParams({ month })} options={meta?.months} />
      </FilterBar>
      {meta && meta.drafts > 0 && <Text size="sm" c="dimmed" mb="sm">{meta.drafts} brouillon(s) à valider</Text>}
      <DataGrid id="delivery-notes" records={data?.items} columns={columns} fetching={isFetching}
        emptyText="Aucun bon de livraison : créez le premier."
        selection={driver ? undefined : {
          selected, onChange: setSelected,
          actions: () => <Can>
            <Button size="compact-sm" disabled={!billable.length || !sameClient} loading={invoice.pending}
              title={!sameClient && billable.length ? "Une facture ne reprend que les bons d'un même client" : "Bons livrés non facturés de la sélection"}
              onClick={() => void invoice.run(billable.map((n) => n.id))}>Facturer ({billable.length})</Button>
          </Can>,
        }} />
    </>
  );
}

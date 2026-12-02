// Ventes › Livraisons › Commandes clients (/customer-orders/) : liste (état calculé, client, recherche), livraison
// souhaitée, retard. Une commande se confirme (C-AAAA-NNNN), se livre par bons (partiels possibles) et ne se facture
// pas : on facture les bons.
import { Anchor, Button, Group, Select } from "@mantine/core";
import { useList } from "../../api/resources";
import { Can } from "../../components/Can";
import { DataGrid, type GridColumn } from "../../components/DataGrid";
import { FilterBar, SearchInput, useUrlParams } from "../../components/FilterBar";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/format";
import { AppLink } from "../../app/navigation";
import type { Option } from "../purchases/types";
import { ORDER_TONES, ORDERS_KEY, type OrderRow } from "./types";

const FILTERS = { q: "", status: "", entity_id: "" };

export default function CustomerOrdersPage() {
  const [params, setParams] = useUrlParams(FILTERS);
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  const { data, isFetching } = useList<OrderRow, { statuses: Option[]; clients: Option[] }>(
    ORDERS_KEY, `/api/v1/customer-orders${query ? `?${query}` : ""}`);
  const columns: GridColumn<OrderRow>[] = [
    { accessor: "issue_date", title: "Date", hideable: false, render: (o) => <span className="lv-num">{formatDate(o.issue_date)}</span> },
    { accessor: "number", title: "Numéro", hideable: false, render: (o) =>
      <Anchor component={AppLink} href={`/customer-orders/${o.id}`} size="sm" className="lv-num">{o.number ?? "brouillon"}</Anchor> },
    { accessor: "client", title: "Client", render: (o) => <Anchor component={AppLink} href={`/entities/${o.client.id}`} size="sm">{o.client.name}</Anchor> },
    { accessor: "requested_date", title: "Livraison souhaitée", render: (o) => <Group gap={6} wrap="nowrap">
      <span className="lv-num">{formatDate(o.requested_date)}</span>{o.late && <StatusBadge tone="gap">en retard</StatusBadge>}</Group> },
    { accessor: "status", title: "État", render: (o) => <StatusBadge tone={ORDER_TONES[o.status]}>{o.status_label}</StatusBadge> },
    { accessor: "untaxed_cents", title: "HT", textAlign: "right", render: (o) => <MoneyText cents={o.untaxed_cents} size="sm" /> },
    { accessor: "purchase_order", title: "Réf. client" },
  ];
  return (
    <>
      <PageHeader title="Commandes clients"
        description="Commandes confirmées puis livrées par bons de livraison, en une ou plusieurs fois ; on facture les bons."
        actions={<>
          <Button variant="default" component={AppLink} href="/customer-orders/to-deliver">À livrer</Button>
          <Can><Button component={AppLink} href="/customer-orders/new">Nouvelle commande</Button></Can></>} />
      <FilterBar>
        <SearchInput value={params.q} onChange={(q) => setParams({ q })} placeholder="Numéro, client, référence…" />
        <Select label="État" placeholder="Tous" clearable data={data?.meta?.statuses ?? []} value={params.status || null}
          onChange={(status) => setParams({ status: status ?? "" })} w={180} />
        <Select label="Client" placeholder="Tous" clearable searchable data={data?.meta?.clients ?? []} value={params.entity_id || null}
          onChange={(entity_id) => setParams({ entity_id: entity_id ?? "" })} w={220} />
      </FilterBar>
      <DataGrid id="customer-orders" records={data?.items} columns={columns} fetching={isFetching}
        emptyText="Aucune commande : saisissez la première, ou transformez un devis accepté." />
    </>
  );
}

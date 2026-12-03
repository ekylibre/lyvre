// Ventes › Livraisons › À confirmer (/customer-orders/due) : commandes préparées par les commandes permanentes (une
// semaine avant la livraison souhaitée), à vérifier — modifier les quantités — puis confirmer en lot (lot L3).
import { useState } from "react";
import { Anchor, Button, Text } from "@mantine/core";
import { api } from "../../api/client";
import { useAction, useList, type Notice } from "../../api/resources";
import { Can } from "../../components/Can";
import { DataGrid, type GridColumn } from "../../components/DataGrid";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { formatDate } from "../../lib/format";
import { AppLink } from "../../app/navigation";
import { ORDERS_KEY, type OrderRow } from "./types";

export default function DueOrdersPage() {
  const { data, isFetching } = useList<OrderRow, { prepared: number }>([...ORDERS_KEY, "due"], "/api/v1/customer-orders/due");
  const [selected, setSelected] = useState<OrderRow[]>([]);
  const confirm = useAction((ids: number[]) => api.post<{ notices: Notice[] }>("/api/v1/customer-orders/confirm-batch", { ids }),
    { invalidate: [ORDERS_KEY] });
  const columns: GridColumn<OrderRow>[] = [
    { accessor: "requested_date", title: "Livraison souhaitée", hideable: false, render: (o) => <span className="lv-num">{formatDate(o.requested_date)}</span> },
    { accessor: "client", title: "Client", render: (o) => <Anchor component={AppLink} href={`/customer-orders/${o.id}`} size="sm">{o.client.name}</Anchor> },
    { accessor: "lines_count", title: "Lignes", textAlign: "right" },
    { accessor: "untaxed_cents", title: "HT", textAlign: "right", render: (o) => <MoneyText cents={o.untaxed_cents} size="sm" /> },
    { accessor: "id", title: "", render: (o) => <Can><Anchor component={AppLink} href={`/customer-orders/${o.id}/edit`} size="sm">Ajuster</Anchor></Can> },
  ];
  return (
    <>
      <PageHeader title="Commandes à confirmer"
        description="Préparées par les commandes permanentes, une semaine avant la livraison : ajustez les quantités si besoin, puis confirmez."
        actions={<Button variant="default" component={AppLink} href="/customer-orders/recurring">Commandes permanentes</Button>} />
      {(data?.meta?.prepared ?? 0) > 0 && <Text size="sm" mb="sm">{data!.meta!.prepared} commande(s) préparée(s) à l'instant.</Text>}
      <DataGrid id="due-orders" records={data?.items} columns={columns} fetching={isFetching} emptyText="Aucune commande à confirmer."
        selection={{ selected, onChange: setSelected, actions: () => (
          <Button size="compact-sm" disabled={!selected.length} loading={confirm.isPending}
            onClick={() => confirm.mutate(selected.map((o) => o.id), { onSuccess: () => setSelected([]) })}>
            Confirmer ({selected.length})</Button>) }} />
    </>
  );
}

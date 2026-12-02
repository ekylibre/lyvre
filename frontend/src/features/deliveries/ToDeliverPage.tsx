// Ventes › Livraisons › À livrer (/customer-orders/to-deliver) : commandes confirmées non entièrement livrées, par date
// de livraison souhaitée (retards signalés), « Préparer la livraison » ; commandé non livré par produit et par semaine
// de livraison souhaitée (D13 : aucune réservation de stock, une aide à la préparation).
import { Anchor, Button, Center, Group, Loader, Paper, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { Can } from "../../components/Can";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import { DELIVERIES_KEY, ORDER_TONES, ORDERS_KEY, type BacklogRow, type OrderRow } from "./types";

const weekLabel = (monday: string) => `sem. du ${formatDate(monday)}`;

export default function ToDeliverPage() {
  const goTo = useGoTo();
  const { data } = useQuery({ queryKey: [...ORDERS_KEY, "to-deliver"],
    queryFn: () => api.get<{ items: OrderRow[]; backlog: BacklogRow[] }>("/api/v1/customer-orders/to-deliver") });
  const prepare = useAction((id: number) => api.post<{ item: { id: number }; notices: Notice[] }>(`/api/v1/customer-orders/${id}/prepare-delivery`),
    { invalidate: [DELIVERIES_KEY, ORDERS_KEY] });
  if (!data) return <Center h={300}><Loader /></Center>;
  const weeks = [...new Set(data.backlog.flatMap((r) => Object.keys(r.weeks)))].sort();
  return (
    <>
      <PageHeader title="Commandes à livrer" description="Commandes confirmées dont il reste quelque chose à livrer, par date de livraison souhaitée."
        actions={<Can><Button component={AppLink} href="/customer-orders/new">Nouvelle commande</Button></Can>} />
      <Paper p={0} mb="md">
        {data.items.length === 0 ? <Text c="dimmed" ta="center" p="xl">Aucune commande à livrer.</Text> : (
          <Table.ScrollContainer minWidth={640}>
            <Table>
              <Table.Thead><Table.Tr><Table.Th>Livraison souhaitée</Table.Th><Table.Th>Commande</Table.Th><Table.Th>Client</Table.Th>
                <Table.Th>État</Table.Th><Table.Th ta="right">HT</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {data.items.map((o) => (
                  <Table.Tr key={o.id}>
                    <Table.Td><Group gap={6} wrap="nowrap"><span className="lv-num">{formatDate(o.requested_date) || "—"}</span>
                      {o.late && <StatusBadge tone="gap">en retard</StatusBadge>}</Group></Table.Td>
                    <Table.Td><Anchor component={AppLink} href={`/customer-orders/${o.id}`} size="sm" className="lv-num">{o.number}</Anchor></Table.Td>
                    <Table.Td>{o.client.name}</Table.Td>
                    <Table.Td><StatusBadge tone={ORDER_TONES[o.status]}>{o.status_label}</StatusBadge></Table.Td>
                    <Table.Td ta="right"><MoneyText cents={o.untaxed_cents} size="sm" /></Table.Td>
                    <Table.Td ta="right"><Can><Button size="compact-sm" loading={prepare.isPending && prepare.variables === o.id}
                      onClick={() => prepare.mutate(o.id, { onSuccess: (r) => goTo(`/delivery-notes/${r.item.id}/edit`) })}>
                      Préparer la livraison</Button></Can></Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        )}
      </Paper>
      {data.backlog.length > 0 && (
        <Paper p="md">
          <Title order={3} mb="xs">Commandé non livré, par semaine</Title>
          <Table.ScrollContainer minWidth={480}>
            <Table>
              <Table.Thead><Table.Tr><Table.Th>Produit</Table.Th>{weeks.map((w) => <Table.Th key={w} ta="right">{weekLabel(w)}</Table.Th>)}
                <Table.Th ta="right">Total</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {data.backlog.map((r) => (
                  <Table.Tr key={`${r.label}-${r.unit}`}>
                    <Table.Td>{r.label}</Table.Td>
                    {weeks.map((w) => <Table.Td key={w} ta="right" className="lv-num">{r.weeks[w] ? `${r.weeks[w]} ${r.unit}` : ""}</Table.Td>)}
                    <Table.Td ta="right" className="lv-num" fw={600}>{r.total} {r.unit}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        </Paper>
      )}
    </>
  );
}

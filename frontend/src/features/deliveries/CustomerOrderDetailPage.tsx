// Ventes › Livraisons › Commande (/customer-orders/<id>) : client, livraison souhaitée, lignes avec commandé / livré /
// reste à livrer, bons de livraison de la commande ; brouillon : modifier, supprimer, confirmer (C-AAAA-NNNN, accusé de
// commande) ; confirmée : préparer la livraison (bon brouillon du reste à livrer), modifier tant que rien n'est livré,
// solder (reliquat abandonné), annuler (rien de livré), copier, envoyer l'accusé de commande.
import { useState } from "react";
import { useParams } from "react-router";
import { Alert, Anchor, Button, Center, Grid, Group, List, Loader, Paper, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { Can } from "../../components/Can";
import { ConfirmButton } from "../../components/ConfirmButton";
import { FormBody } from "../../components/ApiForm";
import { FormModal } from "../../components/FormModal";
import { useIntegrationGuard } from "../../components/IntegrationRequired";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import { DELIVERIES_KEY, DELIVERY_TONES, ORDER_TONES, ORDERS_KEY, formatAddress, type OrderDetail } from "./types";

function ReasonForm({ order, action, onDone }: { order: OrderDetail; action: "close" | "cancel"; onDone: (item?: OrderDetail) => void }) {
  const [reason, setReason] = useState("");
  const send = useAction(() => api.post<{ item: OrderDetail; notices: Notice[] }>(`/api/v1/customer-orders/${order.id}/${action}`, { reason }),
    { invalidate: [ORDERS_KEY] });
  const fullyDelivered = order.status === "delivered";
  return (
    <form onSubmit={(e) => { e.preventDefault(); send.mutate(undefined, { onSuccess: (r) => onDone(r.item) }); }}>
      <FormBody submitLabel={action === "close" ? "Solder la commande" : "Annuler la commande"} onCancel={() => onDone()} loading={send.isPending}>
        <TextInput label="Motif" required={!(action === "close" && fullyDelivered)} data-autofocus value={reason}
          onChange={(e) => setReason(e.currentTarget.value)}
          placeholder={action === "close" ? "Fin de saison, rupture, le client renonce au reste…" : "Commande retirée par le client…"} />
        <Text size="sm" c="dimmed">{action === "close"
          ? "Le reste à livrer est abandonné ; les bons déjà livrés se facturent normalement."
          : "La commande est annulée ; un bon brouillon préparé perd son lien avec elle."}</Text>
      </FormBody>
    </form>
  );
}

export default function CustomerOrderDetailPage() {
  const id = Number(useParams().sale_id);
  const client = useQueryClient();
  const goTo = useGoTo();
  const key = [...ORDERS_KEY, id];
  const { data, error } = useQuery({ queryKey: key, retry: false,
    queryFn: () => api.get<{ item: OrderDetail }>(`/api/v1/customer-orders/${id}`) });
  const [modal, setModal] = useState<"close" | "cancel" | null>(null);
  const smtp = useIntegrationGuard("smtp", "L'envoi par email");
  const refresh = (item: OrderDetail) => { client.setQueryData(key, { item }); void client.invalidateQueries({ queryKey: ORDERS_KEY }); };
  const confirm = useAction(() => api.post<{ item: OrderDetail; notices: Notice[] }>(`/api/v1/customer-orders/${id}/confirm`));
  const remove = useAction(() => api.delete<{ notices: Notice[] }>(`/api/v1/customer-orders/${id}`), { invalidate: [ORDERS_KEY] });
  const copy = useAction(() => api.post<{ item: OrderDetail; notices: Notice[] }>(`/api/v1/customer-orders/${id}/copy`), { invalidate: [ORDERS_KEY] });
  const prepare = useAction(() => api.post<{ item: { id: number }; notices: Notice[] }>(`/api/v1/customer-orders/${id}/prepare-delivery`),
    { invalidate: [DELIVERIES_KEY, ORDERS_KEY] });
  const send = useAction((to: string[]) => api.post<{ notices: Notice[] }>(`/api/v1/sales/${id}/send`, { to }), { invalidate: [ORDERS_KEY] });

  if (error) return <Alert color="brique" mt="md">{(error as Error).message}</Alert>;
  if (!data) return <Center h={300}><Loader /></Center>;
  const o = data.item;
  const draft = o.status === "draft";
  const open = o.status === "confirmed" || o.status === "partially_delivered";
  const nothingDelivered = o.lines.every((l) => l.delivered === "0");
  return (
    <>
      <PageHeader title={`Commande ${o.number ?? "brouillon"}`}
        description={<Group component="span" gap={8}>
          <StatusBadge tone={ORDER_TONES[o.status]}>{o.status_label}</StatusBadge>
          {o.late && <StatusBadge tone="gap">en retard</StatusBadge>}
          <Anchor component={AppLink} href={`/entities/${o.client.id}`} size="sm">{o.client.name}</Anchor>
          {o.quote && <span>du devis <Anchor component={AppLink} href={`/sales/${o.quote.id}`} size="sm">{o.quote.number}</Anchor></span>}
        </Group>}
        actions={<>
          <Can>
            {(draft || (o.status === "confirmed" && nothingDelivered)) &&
              <Button variant="default" component={AppLink} href={`/customer-orders/${id}/edit`}>Modifier</Button>}
            {draft && <ConfirmButton title="Supprimer ce brouillon ?" confirmLabel="Supprimer" loading={remove.isPending}
              onConfirm={() => remove.mutate(undefined, { onSuccess: () => goTo("/customer-orders/") })}>Supprimer</ConfirmButton>}
            {draft && <ConfirmButton danger={false} disabled={o.confirm_problems.length > 0} loading={confirm.isPending}
              title="Confirmer la commande ?" confirmLabel="Confirmer"
              message="La commande reçoit son numéro et son accusé de commande en PDF. Elle reste modifiable tant que rien n'est livré."
              onConfirm={() => confirm.mutate(undefined, { onSuccess: (r) => refresh(r.item) })}>Confirmer</ConfirmButton>}
            {open && <Button loading={prepare.isPending}
              onClick={() => prepare.mutate(undefined, { onSuccess: (r) => goTo(`/delivery-notes/${r.item.id}/edit`) })}>Préparer la livraison</Button>}
            {!draft && o.status !== "canceled" && <Button variant="default" onClick={smtp.guard(() => send.mutate(o.recipients))} loading={send.isPending}
              title={o.recipients.join(", ") || "Email du client à renseigner (fiche du tiers)"}>Envoyer</Button>}
            {(open || o.status === "delivered") && <Button variant="default" onClick={() => setModal("close")}>Solder</Button>}
            {o.status === "confirmed" && nothingDelivered && <Button variant="default" onClick={() => setModal("cancel")}>Annuler</Button>}
            {!draft && <Button variant="default" loading={copy.isPending}
              onClick={() => copy.mutate(undefined, { onSuccess: (r) => goTo(`/customer-orders/${r.item.id}/edit`) })}>Copier</Button>}
          </Can>
          <Button variant="default" component="a" href={o.pdf_url} target="_blank">{draft ? "Aperçu PDF" : "Accusé de commande"}</Button>
          <Button variant="default" component={AppLink} href="/customer-orders/">Commandes</Button>
        </>} />
      {draft && o.confirm_problems.length > 0 && (
        <Alert color="paille" mb="md" title="Avant de confirmer :">
          <List size="sm">{o.confirm_problems.map((p) => <List.Item key={p}>{p}</List.Item>)}</List>
        </Alert>
      )}
      {o.closed_reason && <Alert color="ardoise" mb="md">{o.status === "canceled" ? "Annulée" : "Soldée"} : {o.closed_reason}</Alert>}

      <Grid mb="md">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Paper p="md">
            <Text size="sm" c="dimmed">Client</Text>
            <Text fw={600}>{o.client.name}</Text>
            {o.delivery_address
              ? <Text size="sm">Livraison : {formatAddress(o.delivery_address)}</Text>
              : <Text size="sm">{formatAddress(o.client)}</Text>}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Paper p="md">
            <Group gap="xl">
              <div><Text size="sm" c="dimmed">Commande du</Text><Text className="lv-num">{formatDate(o.issue_date)}</Text></div>
              <div><Text size="sm" c="dimmed">Livraison souhaitée</Text><Text className="lv-num">{formatDate(o.requested_date) || "—"}</Text></div>
              {o.purchase_order && <div><Text size="sm" c="dimmed">Référence client</Text><Text>{o.purchase_order}</Text></div>}
              <div><Text size="sm" c="dimmed">Total HT</Text><MoneyText cents={o.untaxed_cents} /></div>
            </Group>
          </Paper>
        </Grid.Col>
      </Grid>

      <Paper p={0} mb="md">
        <Table.ScrollContainer minWidth={640}>
          <Table>
            <Table.Thead><Table.Tr><Table.Th>Désignation</Table.Th><Table.Th ta="right">Commandé</Table.Th>
              <Table.Th ta="right">Livré</Table.Th><Table.Th ta="right">Reste à livrer</Table.Th><Table.Th ta="right">PU HT</Table.Th>
              <Table.Th ta="right">HT</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {o.lines.map((l) => (
                <Table.Tr key={l.id}>
                  <Table.Td>{l.label}{l.description && <Text size="xs" c="dimmed">{l.description}</Text>}</Table.Td>
                  <Table.Td ta="right" className="lv-num">{l.ordered} {l.unit}</Table.Td>
                  <Table.Td ta="right" className="lv-num">{l.delivered}</Table.Td>
                  <Table.Td ta="right" className="lv-num" fw={l.remaining_milli > 0 && open ? 600 : undefined}>{l.remaining}</Table.Td>
                  <Table.Td ta="right" className="lv-num">{l.unit_price} €</Table.Td>
                  <Table.Td ta="right"><MoneyText cents={l.untaxed_cents} size="sm" /></Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Paper>

      <Paper p="md">
        <Title order={3} mb="xs">Bons de livraison</Title>
        {o.notes.length === 0 ? <Text size="sm" c="dimmed">Aucun bon : « Préparer la livraison » crée un bon avec le reste à livrer.</Text> : (
          <Stack gap={4}>
            {o.notes.map((n) => (
              <Group key={n.id} gap="sm">
                <Anchor component={AppLink} href={`/delivery-notes/${n.id}`} size="sm" className="lv-num">{n.number ?? "brouillon"}</Anchor>
                <Text size="sm" className="lv-num">{formatDate(n.delivered_on)}</Text>
                <StatusBadge tone={DELIVERY_TONES[n.status]}>{n.status_label}</StatusBadge>
                {n.invoice && <Anchor component={AppLink} href={`/sales/${n.invoice.id}`} size="sm">facture {n.invoice.number ?? "brouillon"}</Anchor>}
              </Group>
            ))}
          </Stack>
        )}
      </Paper>

      <FormModal opened={modal !== null} onClose={() => setModal(null)} title={modal === "close" ? `Solder ${o.number}` : `Annuler ${o.number}`}>
        {modal && <ReasonForm order={o} action={modal} onDone={(item) => { setModal(null); if (item) refresh(item); }} />}
      </FormModal>
    </>
  );
}

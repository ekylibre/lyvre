// Ventes › Livraisons › Bon (/delivery-notes/<id>) : client et adresse de livraison, lignes (prix du bon ou du
// catalogue), PDF ; brouillon : modifier, supprimer, valider ; livré : facturer, copier, annuler ou corriger (motif,
// D6 : le bon reste numéroté et annulé, la copie est un brouillon) ; lien vers la facture.
import { useState } from "react";
import { useParams } from "react-router";
import { Alert, Anchor, Button, Center, Grid, Group, List, Loader, Paper, Table, TagsInput, Text, TextInput } from "@mantine/core";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { useCan } from "../../api/session";
import { useIntegrationGuard } from "../../components/IntegrationRequired";
import { Can } from "../../components/Can";
import { ConfirmButton } from "../../components/ConfirmButton";
import { FormBody } from "../../components/ApiForm";
import { FormModal } from "../../components/FormModal";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate, formatDateTime } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import { useInvoiceNotes } from "./DeliveryNotesPage";
import { DELIVERIES_KEY, DELIVERY_TONES, formatAddress, type DeliveryNoteDetail } from "./types";

function ReasonForm({ note, action, onDone }: { note: DeliveryNoteDetail; action: "cancel" | "correct"; onDone: (item?: DeliveryNoteDetail) => void }) {
  const [reason, setReason] = useState("");
  const send = useAction(() => api.post<{ item: DeliveryNoteDetail; notices: Notice[] }>(`/api/v1/delivery-notes/${note.id}/${action}`, { reason }),
    { invalidate: [DELIVERIES_KEY] });
  return (
    <form onSubmit={(e) => { e.preventDefault(); send.mutate(undefined, { onSuccess: (r) => onDone(r.item) }); }}>
      <FormBody submitLabel={action === "cancel" ? "Annuler le bon" : "Annuler et corriger une copie"} onCancel={() => onDone()} loading={send.isPending}>
        <TextInput label="Motif" required data-autofocus value={reason} onChange={(e) => setReason(e.currentTarget.value)}
          placeholder={action === "cancel" ? "Livraison refusée, erreur de client…" : "Quantité erronée, produit oublié…"} />
        <Text size="sm" c="dimmed">Le bon {note.number} reste numéroté, marqué annulé.{action === "correct" && " Une copie modifiable est créée, à valider ensuite."}</Text>
      </FormBody>
    </form>
  );
}

function SendForm({ note, onDone }: { note: DeliveryNoteDetail; onDone: (item?: DeliveryNoteDetail) => void }) {
  const [to, setTo] = useState<string[]>(note.recipients);
  const send = useAction(() => api.post<{ item: DeliveryNoteDetail; notices: Notice[] }>(`/api/v1/delivery-notes/${note.id}/send`, { to }),
    { invalidate: [DELIVERIES_KEY] });
  return (
    <form onSubmit={(e) => { e.preventDefault(); send.mutate(undefined, { onSuccess: (r) => onDone(r.item) }); }}>
      <FormBody submitLabel="Envoyer" onCancel={() => onDone()} loading={send.isPending}>
        <TagsInput label="Destinataires" required value={to} onChange={setTo} description="Email du client (fiche du tiers) ; Entrée pour ajouter une adresse." />
        <Text size="sm" c="dimmed">Le PDF du bon est joint.</Text>
      </FormBody>
    </form>
  );
}

export default function DeliveryNoteDetailPage() {
  const id = Number(useParams().note_id);
  const client = useQueryClient();
  const goTo = useGoTo();
  const key = [...DELIVERIES_KEY, id];
  const { data, error } = useQuery({ queryKey: key, retry: false,
    queryFn: () => api.get<{ item: DeliveryNoteDetail }>(`/api/v1/delivery-notes/${id}`) });
  const [modal, setModal] = useState<"cancel" | "correct" | "send" | null>(null);
  const driver = useCan().deliveryOnly;
  const smtp = useIntegrationGuard("smtp", "L'envoi par email");
  const refresh = (item: DeliveryNoteDetail) => { client.setQueryData(key, { item }); void client.invalidateQueries({ queryKey: DELIVERIES_KEY }); };
  const deliver = useAction(() => api.post<{ item: DeliveryNoteDetail; notices: Notice[] }>(`/api/v1/delivery-notes/${id}/deliver`));
  const remove = useAction(() => api.delete<{ notices: Notice[] }>(`/api/v1/delivery-notes/${id}`), { invalidate: [DELIVERIES_KEY] });
  const copy = useAction(() => api.post<{ item: DeliveryNoteDetail; notices: Notice[] }>(`/api/v1/delivery-notes/${id}/copy`),
    { invalidate: [DELIVERIES_KEY] });
  const invoice = useInvoiceNotes();

  if (error) return <Alert color="brique" mt="md">{(error as Error).message}</Alert>;
  if (!data) return <Center h={300}><Loader /></Center>;
  const n = data.item;
  const draft = n.status === "draft";
  return (
    <>
      <PageHeader title={`Bon de livraison ${n.number ?? "brouillon"}`}
        description={<Group component="span" gap={8}>
          <StatusBadge tone={DELIVERY_TONES[n.status]}>{n.status_label}</StatusBadge>
          <Anchor component={AppLink} href={`/entities/${n.client.id}`} size="sm">{n.client.name}</Anchor>
          {n.invoice && <span>facture <Anchor component={AppLink} href={`/sales/${n.invoice.id}`} size="sm" className="lv-num">
            {n.invoice.number ?? "brouillon"}</Anchor></span>}
          {n.order && <span>commande <Anchor component={AppLink} href={`/customer-orders/${n.order.id}`} size="sm" className="lv-num">
            {n.order.number}</Anchor></span>}
          {n.copied_from_id && <span>corrige le <Anchor component={AppLink} href={`/delivery-notes/${n.copied_from_id}`} size="sm">bon annulé</Anchor></span>}
        </Group>}
        actions={<>
          <Can>
            {draft && <Button variant="default" component={AppLink} href={`/delivery-notes/${id}/edit`}>Modifier</Button>}
            {draft && <ConfirmButton title="Supprimer ce brouillon ?" confirmLabel="Supprimer" loading={remove.isPending}
              onConfirm={() => remove.mutate(undefined, { onSuccess: () => goTo("/delivery-notes/") })}>Supprimer</ConfirmButton>}
            {draft && <ConfirmButton danger={false} disabled={n.deliver_problems.length > 0} loading={deliver.isPending}
              title="Valider le bon ?" confirmLabel="Valider"
              message="Le bon reçoit son numéro et son PDF ; il ne pourra plus être modifié (on le corrige par annulation et copie)."
              onConfirm={() => deliver.mutate(undefined, { onSuccess: (r) => refresh(r.item) })}>Valider</ConfirmButton>}
            {n.status === "delivered" && !driver && <Button loading={invoice.pending} onClick={() => void invoice.run([n.id])}>Facturer</Button>}
            {n.status === "delivered" && <Button variant="default" onClick={smtp.guard(() => setModal("send"))}>Envoyer</Button>}
            {n.status !== "draft" && <Button variant="default" loading={copy.isPending}
              onClick={() => copy.mutate(undefined, { onSuccess: (r) => goTo(`/delivery-notes/${r.item.id}/edit`) })}>Copier</Button>}
            {n.status === "delivered" && <Button variant="default" onClick={() => setModal("correct")}>Corriger</Button>}
            {n.status === "delivered" && <Button variant="default" onClick={() => setModal("cancel")}>Annuler le bon</Button>}
          </Can>
          <Button variant="default" component="a" href={n.pdf_url} target="_blank">{draft ? "Aperçu PDF" : "PDF"}</Button>
          <Button variant="default" component={AppLink} href="/delivery-notes/">Bons</Button>
        </>} />
      {invoice.splitAlert}
      {draft && n.deliver_problems.length > 0 && (
        <Alert color="paille" mb="md" title="Avant de valider :">
          <List size="sm">{n.deliver_problems.map((p) => <List.Item key={p}>{p}</List.Item>)}</List>
        </Alert>
      )}
      {n.canceled_reason && <Alert color="ardoise" mb="md">Bon annulé : {n.canceled_reason}</Alert>}
      {n.missing_prices > 0 && n.status === "delivered" && (
        <Alert color="paille" mb="md">{n.missing_prices} ligne(s) sans prix, ni sur le bon ni au catalogue : à saisir sur la facture.</Alert>
      )}

      <Grid mb="md">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Paper p="md">
            <Text size="sm" c="dimmed">Livré à</Text>
            <Text fw={600}>{n.client.name}</Text>
            <Text size="sm">{formatAddress(n.address) || "Adresse à compléter (fiche du tiers)"}</Text>
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Paper p="md">
            <Group gap="xl">
              <div><Text size="sm" c="dimmed">Date de livraison</Text><Text className="lv-num">{formatDate(n.delivered_on)}</Text></div>
              <div><Text size="sm" c="dimmed">Livraison</Text><Text>{n.mode_label}{n.carrier_name && ` — ${n.carrier_name}`}</Text></div>
              {n.customer_reference && <div><Text size="sm" c="dimmed">Référence client</Text><Text>{n.customer_reference}</Text></div>}
            </Group>
            {n.note && <Text size="sm" mt="sm">{n.note}</Text>}
          </Paper>
        </Grid.Col>
      </Grid>

      <Paper p={0} mb="md">
        <Table.ScrollContainer minWidth={520}>
          <Table>
            <Table.Thead><Table.Tr><Table.Th>Désignation</Table.Th><Table.Th ta="right">Quantité</Table.Th>
              <Table.Th ta="right">PU HT</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {n.lines.map((l) => (
                <Table.Tr key={l.id}>
                  <Table.Td>{l.label}{l.description && <Text size="xs" c="dimmed">{l.description}</Text>}</Table.Td>
                  <Table.Td ta="right" className="lv-num">{l.quantity} {l.unit}</Table.Td>
                  <Table.Td ta="right" className="lv-num">{l.unit_price ? `${l.unit_price} €`
                    : l.catalog_price ? <Text span size="sm" c="dimmed" title="Prix du catalogue">{l.catalog_price} € (catalogue)</Text>
                    : <Text span size="sm" c="var(--lv-brique)">sans prix</Text>}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        <Group justify="flex-end" p="md"><Text size="sm">HT estimé <MoneyText cents={n.estimated_cents} size="sm" /></Text></Group>
      </Paper>

      {n.emails.length > 0 && (
        <Paper p="md" mb="md">
          <Text fw={600} size="sm" mb={4}>Envois</Text>
          {n.emails.map((e) => <Text key={e.sent_at + e.recipients} size="sm" c={e.status === "failed" ? "var(--lv-brique)" : undefined}>
            {formatDateTime(e.sent_at)} — {e.recipients}{e.status === "failed" && ` : échec (${e.error})`}</Text>)}
        </Paper>
      )}

      <FormModal opened={modal === "send"} onClose={() => setModal(null)} title={`Envoyer le bon ${n.number}`}>
        {modal === "send" && <SendForm note={n} onDone={(item) => { setModal(null); if (item) refresh(item); }} />}
      </FormModal>
      <FormModal opened={modal === "cancel" || modal === "correct"} onClose={() => setModal(null)}
        title={modal === "cancel" ? `Annuler le bon ${n.number}` : `Corriger le bon ${n.number}`}>
        {(modal === "cancel" || modal === "correct") && <ReasonForm note={n} action={modal} onDone={(item) => {
          setModal(null);
          if (!item) return;
          if (modal === "correct") goTo(`/delivery-notes/${item.id}/edit`); else refresh(item);
        }} />}
      </FormModal>
    </>
  );
}

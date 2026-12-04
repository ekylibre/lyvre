// Fiche d'une écriture › pièces justificatives (issue #3, claudedocs/besoins_microba_partie_double_pieces.md § PJ) :
// dépôt en ajout seul, même sur une écriture validée ou d'un exercice clôturé ; retrait tracé avec motif (la pièce
// reste dans l'historique, visible par l'administrateur) ; pièces de l'enregistrement d'origine en lecture.
import { useState } from "react";
import { Alert, Anchor, Badge, Button, FileButton, Group, Paper, Stack, Switch, Text, TextInput, Title } from "@mantine/core";
import { useForm } from "@mantine/form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Paperclip } from "lucide-react";
import { ApiError, api } from "../../api/client";
import { showNotices, useAction, type Notice } from "../../api/resources";
import { useCan } from "../../api/session";
import { upload } from "../../api/upload";
import { FormBody } from "../../components/ApiForm";
import { FormModal } from "../../components/FormModal";
import { AppLink } from "../../app/navigation";
import { ENTRIES_KEY } from "./EntriesPage";

export interface Attachment {
  id: number; name: string; mime: string; size: number; sha256: string; source: string; created_at: string;
  created_by: string | null; removed: boolean; removed_at: string | null; removed_by: string | null;
  removed_reason: string | null; url: string;
}
interface LinkedPiece { origin: string; name: string; url: string; origin_url: string }
interface AttachmentsBody { items: Attachment[]; linked: LinkedPiece[]; exempt: boolean }

const kb = (size: number) => (size >= 1024 * 1024 ? `${(size / 1024 / 1024).toFixed(1)} Mo` : `${Math.max(1, Math.round(size / 1024))} Ko`);
const when = (iso: string) => new Date(iso + "Z").toLocaleString("fr-FR");

function RemoveForm({ entryId, piece, onDone }: { entryId: number; piece: Attachment; onDone: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const form = useForm({ initialValues: { reason: "" } });
  const remove = useAction((values: { reason: string }) =>
    api.post<{ notices: Notice[] }>(`/api/v1/entries/${entryId}/attachments/${piece.id}/remove`, values),
  { invalidate: [[...ENTRIES_KEY, entryId, "attachments"], [...ENTRIES_KEY, "list"]], silent: true });
  return (
    <form onSubmit={form.onSubmit((values) => remove.mutate(values, {
      onSuccess: (body) => { showNotices(body.notices); onDone(); },
      onError: (e) => { setError(e instanceof ApiError ? e.message : "Retrait impossible."); if (e instanceof ApiError) form.setErrors(e.fields); } }))}>
      <FormBody error={error} submitLabel="Retirer la pièce" onCancel={onDone} loading={remove.isPending}>
        <Text size="sm">La pièce « {piece.name} » sort de l'écriture, mais elle est conservée : l'administrateur la retrouve dans
          l'historique des pièces, avec le motif.</Text>
        <TextInput label="Motif du retrait" required data-autofocus {...form.getInputProps("reason")} />
      </FormBody>
    </form>
  );
}

export function EntryAttachments({ entryId, reference }: { entryId: number; reference: string }) {
  const can = useCan();
  const client = useQueryClient();
  const [showRemoved, setShowRemoved] = useState(false);
  const [removing, setRemoving] = useState<Attachment | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const key = [...ENTRIES_KEY, entryId, "attachments", showRemoved];
  const { data } = useQuery({ queryKey: key,
    queryFn: () => api.get<AttachmentsBody>(`/api/v1/entries/${entryId}/attachments${showRemoved ? "?removed=1" : ""}`) });
  const send = async (files: File[]) => {
    if (!files.length) return;
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    setBusy(true); setError(null);
    try {
      const body = await upload<{ notices: Notice[] }>(`/api/v1/entries/${entryId}/attachments`, form);
      showNotices(body.notices);
      void client.invalidateQueries({ queryKey: [...ENTRIES_KEY, entryId, "attachments"] });
      void client.invalidateQueries({ queryKey: [...ENTRIES_KEY, "list"] });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Le dépôt a échoué.");
    } finally {
      setBusy(false);
    }
  };
  const items = data?.items ?? [];
  const linked = data?.linked ?? [];
  return (
    <Paper p="md" mt="md">
      <Group justify="space-between" mb="xs">
        <Title order={3} size="h4">Pièces justificatives</Title>
        <Group gap="sm">
          {can.instanceAdmin && <Switch size="xs" label="Afficher les pièces retirées" checked={showRemoved}
            onChange={(e) => setShowRemoved(e.currentTarget.checked)} />}
          {can.write && (
            <FileButton onChange={(files) => void send(files)} accept="application/pdf,image/jpeg,image/png" multiple>
              {(props) => <Button {...props} size="xs" leftSection={<Paperclip size={14} />} loading={busy}
                aria-label={`Joindre des pièces à l'écriture ${reference}`}>Joindre des pièces</Button>}
            </FileButton>)}
        </Group>
      </Group>
      {error && <Alert color="brique" mb="xs">{error}</Alert>}
      {!items.length && !linked.length && (
        <Text size="sm" c="dimmed">{data?.exempt ? "Écriture sans pièce attendue (à-nouveaux, clôture, inventaire…)."
          : "Aucune pièce. PDF, JPEG ou PNG, 10 Mo au plus ; possible même sur une écriture validée ou un exercice clôturé, sans rien changer aux montants."}</Text>)}
      <Stack gap={6}>
        {items.map((a) => (
          <Group key={a.id} justify="space-between" wrap="nowrap" opacity={a.removed ? 0.6 : 1}>
            <div>
              <Anchor href={a.url} target="_blank" size="sm" td={a.removed ? "line-through" : undefined}>{a.name}</Anchor>
              <Text span size="xs" c="dimmed"> · {kb(a.size)} · déposée le {when(a.created_at)}{a.created_by ? ` par ${a.created_by}` : ""}</Text>
              {a.removed && <Text size="xs" c="var(--lv-brique)">Retirée le {when(a.removed_at!)}{a.removed_by ? ` par ${a.removed_by}` : ""} : {a.removed_reason}</Text>}
            </div>
            {a.removed ? <Badge color="gray" size="sm">Retirée</Badge>
              : can.write && <Button variant="subtle" color="brique" size="compact-xs" onClick={() => setRemoving(a)}>Retirer</Button>}
          </Group>))}
        {linked.map((l) => (
          <Group key={l.url} gap={6}>
            <Anchor href={l.url} target="_blank" size="sm">{l.name}</Anchor>
            <Text span size="xs" c="dimmed">· pièce de <Anchor component={AppLink} href={l.origin_url} size="xs">{l.origin}</Anchor></Text>
          </Group>))}
      </Stack>
      <FormModal opened={!!removing} onClose={() => setRemoving(null)} title="Retirer une pièce">
        {removing && <RemoveForm entryId={entryId} piece={removing} onDone={() => setRemoving(null)} />}
      </FormModal>
    </Paper>
  );
}

// Fiche d'un emprunt (F7a) : caractéristiques, tableau d'amortissement et ses totaux, import du tableau de la
// banque (texte collé, aperçu avant remplacement), retour au calcul, suppression.
import { useState } from "react";
import { useParams } from "react-router";
import { Alert, Button, Center, Group, List, Loader, Paper, SimpleGrid, Table, Text, Textarea, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { Can } from "../../components/Can";
import { ConfirmButton } from "../../components/ConfirmButton";
import { FormBody } from "../../components/ApiForm";
import { FormModal } from "../../components/FormModal";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import { LoanForm } from "./LoanForm";
import { LOANS_KEY, type LoanItem, type LoansMeta } from "./types";

interface Preview { count: number; warnings: string[]; totals: { principal_cents: number; interest_cents: number; insurance_cents: number } }

function BankScheduleForm({ loan, onDone }: { loan: LoanItem; onDone: () => void }) {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const check = useAction(() => api.post<Preview & { notices?: Notice[] }>(`/api/v1/loans/${loan.id}/bank-schedule`, { text, dry_run: true }),
    { silent: true });
  const save = useAction(() => api.post<{ notices: Notice[] }>(`/api/v1/loans/${loan.id}/bank-schedule`, { text }), { invalidate: [LOANS_KEY] });
  const fail = (e: unknown) => setError(e instanceof Error ? e.message : "Tableau illisible.");
  return (
    <form onSubmit={(e) => { e.preventDefault(); setError(null);
      if (preview) save.mutate(undefined, { onSuccess: onDone, onError: fail });
      else check.mutate(undefined, { onSuccess: setPreview, onError: fail }); }}>
      <FormBody error={error} submitLabel={preview ? `Remplacer le tableau (${preview.count} échéances)` : "Vérifier"}
        onCancel={onDone} loading={check.isPending || save.isPending}>
        <Text size="sm">Collez le tableau de la banque (tableur ou PDF), une ligne par échéance :
          <b> date ; capital ; intérêts ; assurance ; capital restant dû</b>. Tabulations ou points-virgules ; l'assurance et le
          restant dû sont facultatifs ; les lignes d'en-tête sont ignorées.</Text>
        <Textarea aria-label="Tableau de la banque" autosize minRows={8} maxRows={20} ff="monospace" value={text}
          onChange={(e) => { setText(e.currentTarget.value); setPreview(null); }} />
        {preview && (
          <Alert color={preview.warnings.length ? "paille" : "green"} variant="light"
            title={`${preview.count} échéances : capital ${(preview.totals.principal_cents / 100).toLocaleString("fr-FR", { minimumFractionDigits: 2 })} €`}>
            {preview.warnings.length ? <List size="sm">{preview.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}</List>
              : <Text size="sm">Le tableau concorde avec la fiche.</Text>}
          </Alert>)}
      </FormBody>
    </form>
  );
}

export default function LoanDetailPage() {
  const id = Number(useParams().loan_id);
  const goTo = useGoTo();
  const { data } = useQuery({ queryKey: [...LOANS_KEY, id], queryFn: () => api.get<{ item: LoanItem; meta: LoansMeta }>(`/api/v1/loans/${id}`) });
  const [modal, setModal] = useState<null | "edit" | "bank">(null);
  const remove = useAction(() => api.delete<{ notices: Notice[] }>(`/api/v1/loans/${id}`), { invalidate: [LOANS_KEY] });
  const recompute = useAction(() => api.post<{ notices: Notice[] }>(`/api/v1/loans/${id}/computed-schedule`), { invalidate: [LOANS_KEY] });
  if (!data) return <Center h={300}><Loader /></Center>;
  const l = data.item;
  const today = new Date().toISOString().slice(0, 10);
  return (
    <>
      <PageHeader title={l.label}
        description={<Group component="span" gap={8}><StatusBadge tone={l.schedule_source === "computed" ? "neutral" : "info"}>{l.schedule_source_label}</StatusBadge>
          <span className="lv-num">{l.account.code}</span><span>{[l.lender, l.number].filter(Boolean).join(" · ")}</span></Group>}
        actions={<>
          <Can>
            <Button variant="default" onClick={() => setModal("edit")}>Modifier</Button>
            <Button variant="default" onClick={() => setModal("bank")}>Importer le tableau de la banque</Button>
            {l.schedule_source !== "computed" && <ConfirmButton title="Recalculer le tableau depuis la fiche ?" confirmLabel="Recalculer"
              loading={recompute.isPending} onConfirm={() => recompute.mutate(undefined)}>Revenir au calcul</ConfirmButton>}
            <ConfirmButton title={`Supprimer ${l.label} ?`} confirmLabel="Supprimer" loading={remove.isPending}
              onConfirm={() => remove.mutate(undefined, { onSuccess: () => goTo("/loans/") })}>Supprimer</ConfirmButton>
          </Can>
          <Button variant="default" component={AppLink} href="/loans/">Emprunts</Button>
        </>} />
      <SimpleGrid cols={{ base: 2, md: 4 }} mb="md">
        <Paper p="md"><Text size="sm" c="dimmed">Capital emprunté</Text><MoneyText cents={l.principal_cents} fw={700} />
          <Text size="xs" c="dimmed">débloqué le {formatDate(l.start_date)}</Text></Paper>
        <Paper p="md"><Text size="sm" c="dimmed">Taux</Text><Text fw={700}>{l.rate_percent.toLocaleString("fr-FR", { maximumFractionDigits: 4 })} %</Text>
          <Text size="xs" c="dimmed">{l.period_label} · {l.duration_periods} échéances{l.deferral_periods ? ` dont ${l.deferral_periods} de différé` : ""}</Text></Paper>
        <Paper p="md"><Text size="sm" c="dimmed">Restant dû aujourd'hui</Text><MoneyText cents={l.remaining_cents} fw={700} />
          {l.end_date && <Text size="xs" c="dimmed">dernière échéance le {formatDate(l.end_date)}</Text>}</Paper>
        <Paper p="md"><Text size="sm" c="dimmed">Coût du crédit</Text>
          <MoneyText cents={(l.totals?.interest_cents ?? 0) + (l.totals?.insurance_cents ?? 0)} fw={700} />
          <Text size="xs" c="dimmed">intérêts et assurance</Text></Paper>
      </SimpleGrid>
      {!!l.installments?.length && (
        <Paper p="md">
          <Title order={3} size="h4" mb="xs">Tableau d'amortissement</Title>
          <Table striped>
            <Table.Thead><Table.Tr><Table.Th ta="right">N°</Table.Th><Table.Th>Échéance</Table.Th><Table.Th ta="right">Capital</Table.Th>
              <Table.Th ta="right">Intérêts</Table.Th><Table.Th ta="right">Assurance</Table.Th><Table.Th ta="right">Échéance</Table.Th>
              <Table.Th ta="right">Restant dû</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>{l.installments.map((i) => (
              <Table.Tr key={i.position} c={i.due_date < today ? "dimmed" : undefined}>
                <Table.Td ta="right" className="lv-num">{i.position}</Table.Td>
                <Table.Td className="lv-num">{formatDate(i.due_date)}</Table.Td>
                <Table.Td ta="right"><MoneyText cents={i.principal_cents} /></Table.Td>
                <Table.Td ta="right"><MoneyText cents={i.interest_cents} /></Table.Td>
                <Table.Td ta="right"><MoneyText cents={i.insurance_cents} /></Table.Td>
                <Table.Td ta="right"><MoneyText cents={i.total_cents} /></Table.Td>
                <Table.Td ta="right"><MoneyText cents={i.remaining_cents} /></Table.Td>
              </Table.Tr>))}</Table.Tbody>
            {l.totals && <Table.Tfoot><Table.Tr fw={700}><Table.Td /><Table.Td>Total</Table.Td>
              <Table.Td ta="right"><MoneyText cents={l.totals.principal_cents} /></Table.Td>
              <Table.Td ta="right"><MoneyText cents={l.totals.interest_cents} /></Table.Td>
              <Table.Td ta="right"><MoneyText cents={l.totals.insurance_cents} /></Table.Td>
              <Table.Td ta="right"><MoneyText cents={l.totals.total_cents} /></Table.Td><Table.Td /></Table.Tr></Table.Tfoot>}
          </Table>
        </Paper>)}
      {l.notes && <Text size="sm" mt="md">{l.notes}</Text>}
      <FormModal opened={modal === "edit"} onClose={() => setModal(null)} title={`Modifier ${l.label}`} size="xl">
        {modal === "edit" && <LoanForm loan={l} meta={data.meta} onDone={() => setModal(null)} />}
      </FormModal>
      <FormModal opened={modal === "bank"} onClose={() => setModal(null)} title="Tableau de la banque" size="xl">
        {modal === "bank" && <BankScheduleForm loan={l} onDone={() => setModal(null)} />}
      </FormModal>
    </>
  );
}

// Relevés de compte (lots RQ1, RQ3, issue #3 § RB) : mois de l'exercice en cours (récupérés ou manquants) et
// relevés stockés, PDF dans un nouvel onglet ; récupération Qonto au clic ; dépôt d'un ou plusieurs PDF pour tout
// mois passé (sur un compte Qonto, avant son premier relevé Qonto), mois lu dans le nom du fichier ; retrait
// tracé avec motif (droit d'écriture), historique des relevés retirés pour l'administrateur. Aucune suppression.
import { useState } from "react";
import { Anchor, Button, FileButton, Group, Paper, Stack, Table, Text, TextInput } from "@mantine/core";
import { useForm } from "@mantine/form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, api } from "../../api/client";
import { showNotices, useAction, type Notice } from "../../api/resources";
import { upload } from "../../api/upload";
import { FormBody } from "../../components/ApiForm";
import { Can } from "../../components/Can";
import { FormModal } from "../../components/FormModal";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDateTime } from "../../lib/format";
import { BANK_ACCOUNTS_KEY } from "./types";

export interface Statement {
  id: number; source: "qonto" | "upload" | "ekylibre"; file_name: string | null; file_size: number;
  fetched_at: string | null; replaced_at: string | null; url: string;
  period?: string; removed?: boolean; removed_at?: string | null; removed_reason?: string | null;
}
export interface StatementsList {
  items: { period: string; statement: Statement | null }[];
  fiscal_year: { id: number; label: string } | null;
  qonto: { enabled: boolean; available: boolean; message: string | null } | null;
  /** Mois déposables (AAAA-MM, bornes comprises), nul pour une caisse ; `qonto_from` : premier relevé Qonto. */
  upload: { first: string; last: string; qonto_from: string | null } | null;
  /** Relevés retirés (administrateur seulement). */
  removed: Statement[];
}

const MONTHS = ["janv", "fev", "mars", "avr", "mai", "juin", "juil", "aout", "sept", "oct", "nov", "dec"];

/** Mois lu dans le nom d'un relevé : « 2024-05 », « 202405 », « 05-2024 », « mai 2024 »… ; null sinon. */
export function guessMonth(name: string): string | null {
  const text = name.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  const pad = (m: number) => String(m).padStart(2, "0");
  let found = text.match(/(19|20)(\d{2})[-_. ]?(0[1-9]|1[0-2])(?!\d)/);
  if (found) return `${found[1]}${found[2]}-${found[3]}`;
  found = text.match(/(?<!\d)(0[1-9]|1[0-2])[-_. ](19|20)(\d{2})/);
  if (found) return `${found[2]}${found[3]}-${found[1]}`;
  const year = text.match(/(19|20)\d{2}/);
  const month = MONTHS.findIndex((m) => new RegExp(`(^|[^a-z])${m}`).test(text));
  return year && month >= 0 ? `${year[0]}-${pad(month + 1)}` : null;
}

/** « 2026-07 » → « juillet 2026 ». */
export function periodLabel(period: string): string {
  const [year, month] = period.split("-").map(Number);
  return new Date(year, month - 1, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
}

interface Row { file: File; period: string; status: "todo" | "done" | "error"; message: string | null }

/** Dépôt d'un ou plusieurs relevés PDF (RB3), un par mois ; le mois est lu dans le nom du fichier, ou choisi. */
function UploadModal({ bankAccountId, upload: limits, opened, onClose }: {
  bankAccountId: number; upload: NonNullable<StatementsList["upload"]>; opened: boolean; onClose: () => void;
}) {
  const client = useQueryClient();
  const [rows, setRows] = useState<Row[]>([]);
  const [busy, setBusy] = useState(false);
  const add = (files: File[]) => setRows([...rows, ...files.map((file) =>
    ({ file, period: guessMonth(file.name) ?? "", status: "todo" as const, message: null }))]);
  const update = (i: number, patch: Partial<Row>) => setRows((all) => all.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const valid = (period: string) => /^\d{4}-\d{2}$/.test(period) && period >= limits.first && period <= limits.last;
  const pending = rows.filter((r) => r.status !== "done");
  const send = async () => {
    setBusy(true);
    for (const [i, row] of rows.entries()) {
      if (row.status === "done" || !valid(row.period)) continue;
      const form = new FormData();
      form.append("period", row.period);
      form.append("file", row.file);
      try {
        const body = await upload<{ notices: Notice[] }>(`/api/v1/bank-accounts/${bankAccountId}/statements`, form);
        update(i, { status: "done", message: body.notices[0]?.message ?? null });
      } catch (e) {
        update(i, { status: "error", message: e instanceof ApiError ? e.message : "Dépôt impossible." });
      }
    }
    setBusy(false);
    void client.invalidateQueries({ queryKey: [...BANK_ACCOUNTS_KEY, bankAccountId, "statements"] });
  };
  const close = () => { setRows([]); onClose(); };
  const ready = pending.filter((r) => valid(r.period)).length;
  return (
    <FormModal opened={opened} onClose={close} title="Déposer des relevés de compte" size="lg">
      <Stack>
        <Text size="sm">Un PDF par mois, 10 Mo au plus. Le mois est lu dans le nom du fichier (« 2024-05 », « mai 2024 »…) ;
          vérifiez-le ou saisissez-le. Un relevé déjà déposé est remplacé, sauf sur un exercice clôturé : retirez-le
          d'abord.{limits.qonto_from && ` Compte Qonto : mois antérieurs à ${periodLabel(limits.qonto_from)} seulement.`}</Text>
        {rows.length > 0 && (
          <Table verticalSpacing={4}>
            <Table.Thead><Table.Tr><Table.Th>Fichier</Table.Th><Table.Th>Mois</Table.Th><Table.Th>Résultat</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {rows.map((row, i) => (
                <Table.Tr key={`${row.file.name}-${i}`}>
                  <Table.Td><Text size="sm">{row.file.name}</Text></Table.Td>
                  <Table.Td><TextInput size="xs" type="month" aria-label={`Mois de ${row.file.name}`} value={row.period}
                    min={limits.first} max={limits.last} disabled={row.status === "done"}
                    error={row.period && !valid(row.period) ? "Hors des mois déposables" : undefined}
                    onChange={(e) => update(i, { period: e.currentTarget.value, status: "todo", message: null })} /></Table.Td>
                  <Table.Td>{row.status === "done" ? <StatusBadge tone="ok">{row.message ?? "Déposé"}</StatusBadge>
                    : row.message && <Text size="xs" c="var(--lv-brique)">{row.message}</Text>}</Table.Td>
                </Table.Tr>))}
            </Table.Tbody>
          </Table>)}
        <Group justify="space-between">
          <FileButton onChange={add} accept="application/pdf" multiple>
            {(props) => <Button {...props} variant="default">Choisir des PDF</Button>}
          </FileButton>
          <Group>
            <Button variant="default" onClick={close}>{pending.length ? "Annuler" : "Fermer"}</Button>
            <Button disabled={!ready} loading={busy} onClick={() => void send()}>{`Déposer (${ready})`}</Button>
          </Group>
        </Group>
      </Stack>
    </FormModal>
  );
}

/** Retrait tracé d'un relevé (RB2) : motif obligatoire ; le relevé reste dans l'historique. */
function RemoveForm({ bankAccountId, period, statement, onDone }: {
  bankAccountId: number; period: string; statement: Statement; onDone: () => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const form = useForm({ initialValues: { reason: "" } });
  const remove = useAction((values: { reason: string }) =>
    api.post<{ notices: Notice[] }>(`/api/v1/bank-accounts/${bankAccountId}/statements/${statement.id}/remove`, values),
  { invalidate: [[...BANK_ACCOUNTS_KEY, bankAccountId, "statements"]], silent: true });
  return (
    <form onSubmit={form.onSubmit((values) => remove.mutate(values, {
      onSuccess: (body) => { showNotices(body.notices); onDone(); },
      onError: (e) => { setError(e instanceof ApiError ? e.message : "Retrait impossible."); if (e instanceof ApiError) form.setErrors(e.fields); } }))}>
      <FormBody error={error} submitLabel="Retirer le relevé" onCancel={onDone} loading={remove.isPending}>
        <Text size="sm">Le relevé de {periodLabel(period)} sort du mois, mais il est conservé : l'administrateur le retrouve
          dans l'historique, avec le motif. Un autre relevé pourra être déposé pour ce mois.</Text>
        <TextInput label="Motif du retrait" required data-autofocus {...form.getInputProps("reason")} />
      </FormBody>
    </form>
  );
}

export function StatementsCard({ bankAccountId }: { bankAccountId: number }) {
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState<{ period: string; statement: Statement } | null>(null);
  const key = [...BANK_ACCOUNTS_KEY, bankAccountId, "statements"];
  const { data } = useQuery({ queryKey: key,
    queryFn: () => api.get<StatementsList>(`/api/v1/bank-accounts/${bankAccountId}/statements`) });
  const fetch = useAction(() => api.post<{ notices: Notice[] }>(`/api/v1/bank-accounts/${bankAccountId}/statements/fetch`),
    { invalidate: [key] });
  if (!data) return null;
  const qonto = data.qonto;
  const canUpload = !!data.upload;
  // Qonto coupé et rien à déposer ni à montrer : pas de carte.
  if (!qonto?.enabled && !canUpload && !data.items.some((i) => i.statement)) return null;
  const missing = data.items.filter((i) => !i.statement).length;
  return (
    <Paper p="md" mb="md">
      <Group justify="space-between" align="flex-start" mb="xs">
        <div>
          <Text fw={600}>Relevés de compte</Text>
          <Text size="sm" c="dimmed">
            {data.fiscal_year ? `Exercice ${data.fiscal_year.label}` : "Aucun exercice en cours"}
            {missing > 0 && ` — ${missing} mois sans relevé`}</Text>
        </div>
        {qonto?.enabled && <Can><Button variant="default" loading={fetch.isPending} disabled={!qonto.available}
          title={qonto.available ? "Télécharge depuis Qonto les relevés des mois terminés de l'exercice" : qonto.message ?? undefined}
          onClick={() => fetch.mutate(undefined)}>Récupérer les relevés</Button></Can>}
        {canUpload && <Can><Button variant="default" onClick={() => setUploading(true)}>Déposer des relevés</Button></Can>}
      </Group>
      {data.items.length === 0 ? <Text size="sm" c="dimmed">Aucun mois terminé dans l'exercice.</Text> : (
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Mois</Table.Th><Table.Th>Relevé</Table.Th><Table.Th>Obtenu le</Table.Th>
            <Table.Th ta="right">Taille</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {data.items.map(({ period, statement }) => (
              <Table.Tr key={period}>
                <Table.Td>{periodLabel(period)}</Table.Td>
                <Table.Td>{statement
                  ? <Group gap={6}><Anchor href={statement.url} target="_blank" rel="noopener" size="sm">
                      {statement.file_name || `Relevé ${period}`}</Anchor>
                      <StatusBadge tone="info">{statement.source === "qonto" ? "Qonto" : statement.source === "ekylibre" ? "Ekylibre" : "Déposé"}</StatusBadge>
                      {statement.replaced_at && <StatusBadge tone="neutral">Remplacé</StatusBadge>}</Group>
                  : <StatusBadge tone="todo">Manquant</StatusBadge>}</Table.Td>
                <Table.Td className="lv-num">{statement ? formatDateTime(statement.replaced_at ?? statement.fetched_at) : "—"}</Table.Td>
                <Table.Td ta="right" className="lv-num">{statement ? `${Math.max(1, Math.round(statement.file_size / 1024))} Ko` : ""}</Table.Td>
                <Table.Td ta="right">{statement && <Can><Button variant="subtle" color="brique" size="compact-xs"
                  aria-label={`Retirer le relevé de ${periodLabel(period)}`} onClick={() => setRemoving({ period, statement })}>Retirer</Button></Can>}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}
      {data.removed.length > 0 && (
        <Stack gap={4} mt="sm">
          <Text size="sm" fw={600}>Relevés retirés</Text>
          {data.removed.map((s) => (
            <Text key={s.id} size="xs" c="dimmed">
              <Anchor href={s.url} target="_blank" rel="noopener" size="xs" td="line-through">{s.file_name || `Relevé ${s.period}`}</Anchor>
              {` · ${s.period ? periodLabel(s.period) : ""} · retiré le ${formatDateTime(s.removed_at ?? null)} : ${s.removed_reason ?? ""}`}
            </Text>))}
        </Stack>)}
      {data.upload && <UploadModal bankAccountId={bankAccountId} upload={data.upload} opened={uploading}
        onClose={() => setUploading(false)} />}
      <FormModal opened={!!removing} onClose={() => setRemoving(null)} title="Retirer un relevé">
        {removing && <RemoveForm bankAccountId={bankAccountId} period={removing.period} statement={removing.statement}
          onDone={() => setRemoving(null)} />}
      </FormModal>
    </Paper>
  );
}

// Écritures › déposer des pièces en masse (issue #3, claudedocs/besoins_microba_partie_double_pieces.md § PA2) :
// fichiers ou archives zip appariés aux écritures de l'exercice par leur nom (= PieceRef), puis écran de contrôle
// (appariées, ambiguës à choisir, orphelines à rattacher à la main ou à laisser). Rien n'est rattaché avant
// « Rattacher ».
import { useState } from "react";
import { Alert, Badge, Button, Checkbox, Group, Select, SimpleGrid, Stack, Table, Text } from "@mantine/core";
import { Dropzone } from "@mantine/dropzone";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, api } from "../../api/client";
import { showNotices, type Notice } from "../../api/resources";
import { upload } from "../../api/upload";
import { formatDate } from "../../lib/format";
import { ENTRIES_KEY } from "./EntriesPage";

interface Candidate { id: number; reference: string | null; entry_date: string; journal: string; description: string }
type Status = "matched" | "ambiguous" | "orphan" | "duplicate" | "invalid";
interface Item { name: string; size: number; token: string | null; status: Status; entry_id: number | null;
  candidates: Candidate[]; message: string | null }
interface Plan { items: Item[]; counts: Record<Status, number>; problems: string[] }

const STATUS: Record<Status, { label: string; color: string }> = {
  matched: { label: "Appariée", color: "mousse" }, ambiguous: { label: "Ambiguë", color: "paille" },
  orphan: { label: "Sans écriture", color: "gray" }, duplicate: { label: "Déjà jointe", color: "ardoise" },
  invalid: { label: "Refusée", color: "brique" },
};
const label = (c: Candidate) => `${c.reference ?? `#${c.id}`} · ${formatDate(c.entry_date)} · ${c.journal} · ${c.description}`.slice(0, 120);

/** Choix d'une écriture de l'exercice par sa référence ou sa description (orphelines). */
function EntryPicker({ fyId, value, onChange }: { fyId: number; value: number | null; onChange: (id: number | null) => void }) {
  const [search, setSearch] = useState("");
  const { data } = useQuery({ queryKey: [...ENTRIES_KEY, "pick", fyId, search], enabled: search.length >= 2,
    queryFn: () => api.get<{ items: Candidate[] }>(`/api/v1/entries?fy_id=${fyId}&per_page=20&q=${encodeURIComponent(search)}`) });
  const options = (data?.items ?? []).map((c) => ({ value: String(c.id), label: label(c) }));
  return <Select size="xs" searchable clearable placeholder="Rechercher une écriture…" aria-label="Écriture à rattacher"
    data={options} value={value ? String(value) : null} onChange={(v) => onChange(v ? Number(v) : null)}
    searchValue={search} onSearchChange={setSearch} nothingFoundMessage={search.length < 2 ? "2 caractères au moins" : "Aucune écriture"} />;
}

export function BulkPieces({ fyId, onDone }: { fyId: number; onDone: () => void }) {
  const client = useQueryClient();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [chosen, setChosen] = useState<Record<string, number | null>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const send = async (files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    setBusy(true); setError(null);
    try {
      const body = await upload<Plan>(`/api/v1/fiscal-years/${fyId}/attachments/match`, form);
      setPlan(body);
      setChosen(Object.fromEntries(body.items.filter((i) => i.token).map((i) => [i.token!, i.status === "matched" ? i.entry_id : null])));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Le dépôt a échoué.");
    } finally {
      setBusy(false);
    }
  };
  const selected = Object.entries(chosen).filter(([, id]) => id);
  const confirm = async () => {
    setBusy(true); setError(null);
    try {
      const body = await api.post<{ notices: Notice[] }>(`/api/v1/fiscal-years/${fyId}/attachments/attach`,
        { items: selected.map(([token, entry_id]) => ({ token, entry_id })) });
      showNotices(body.notices);
      void client.invalidateQueries({ queryKey: ENTRIES_KEY });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Rattachement impossible.");
    } finally {
      setBusy(false);
    }
  };
  if (!plan) return (
    <Stack>
      <Text size="sm">Chaque fichier est rattaché à l'écriture dont la référence de pièce (PieceRef) est son nom, sans
        l'extension : <b>F123.pdf</b> va à la pièce F123, <b>F123-2.pdf</b> aussi. PDF, JPEG, PNG ou archives zip.</Text>
      {error && <Alert color="brique">{error}</Alert>}
      <Dropzone onDrop={(files) => void send(files)} loading={busy} multiple
        accept={["application/pdf", "image/jpeg", "image/png", "application/zip", "application/x-zip-compressed"]}>
        <Text ta="center" py="lg">Déposez les pièces ou une archive zip, ou cliquez pour les choisir.</Text>
      </Dropzone>
    </Stack>
  );
  return (
    <Stack>
      <SimpleGrid cols={5}>
        {(Object.keys(STATUS) as Status[]).map((s) => (
          <div key={s}><Text size="xs" c="dimmed">{STATUS[s].label}</Text><Text fw={700}>{plan.counts[s]}</Text></div>))}
      </SimpleGrid>
      {plan.problems.map((p) => <Alert key={p} color="paille">{p}</Alert>)}
      {error && <Alert color="brique">{error}</Alert>}
      <Table verticalSpacing={4} striped>
        <Table.Thead><Table.Tr><Table.Th>Fichier</Table.Th><Table.Th>État</Table.Th><Table.Th>Écriture</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>
          {plan.items.map((item, i) => (
            <Table.Tr key={`${item.name}-${i}`}>
              <Table.Td><Text size="sm">{item.name}</Text></Table.Td>
              <Table.Td><Badge size="sm" color={STATUS[item.status].color}>{STATUS[item.status].label}</Badge></Table.Td>
              <Table.Td>
                {item.status === "matched" && item.token && (
                  <Checkbox size="xs" label={label(item.candidates[0])} checked={!!chosen[item.token]}
                    onChange={(e) => setChosen({ ...chosen, [item.token!]: e.currentTarget.checked ? item.entry_id : null })} />)}
                {item.status === "ambiguous" && item.token && (
                  <Select size="xs" clearable placeholder="Choisir l'écriture" aria-label={`Écriture de ${item.name}`}
                    data={item.candidates.map((c) => ({ value: String(c.id), label: label(c) }))}
                    value={chosen[item.token] ? String(chosen[item.token]) : null}
                    onChange={(v) => setChosen({ ...chosen, [item.token!]: v ? Number(v) : null })} />)}
                {item.status === "orphan" && item.token && (
                  <EntryPicker fyId={fyId} value={chosen[item.token] ?? null} onChange={(id) => setChosen({ ...chosen, [item.token!]: id })} />)}
                {item.status === "duplicate" && <Text size="xs" c="dimmed">{label(item.candidates[0])}</Text>}
                {item.status === "invalid" && <Text size="xs" c="var(--lv-brique)">{item.message}</Text>}
              </Table.Td>
            </Table.Tr>))}
        </Table.Tbody>
      </Table>
      <Group justify="flex-end">
        <Button variant="default" onClick={onDone}>Annuler</Button>
        <Button onClick={() => void confirm()} loading={busy} disabled={!selected.length}>{`Rattacher (${selected.length})`}</Button>
      </Group>
    </Stack>
  );
}

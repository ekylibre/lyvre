// Clôture › Inventaire (lot L4, claudedocs/design_livraisons.md § 3.4, D3) : bons livrés au plus tard le dernier jour
// de l'exercice et non facturés à cette date → écriture de factures à établir proposée (D 4181 TTC / C 70x HT /
// C 44587 TVA), passée par l'utilisateur, extournée à l'ouverture de N+1 ; supprimer pour recalculer.
import { Alert, Anchor, Button, Group, Paper, Table, Text } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { MoneyText } from "../../components/Money";
import { AppLink } from "../../app/navigation";
import { formatDate } from "../../lib/format";

interface Accrual {
  notes: { id: number; number: string; delivered_on: string; client: string; untaxed_cents: number;
    invoice: { id: number; number: string | null } | null }[];
  unpriced_lines: number; untaxed_cents: number; vat_cents: number; total_cents: number;
  accounts: { code: string; untaxed_cents: number }[];
  entry: { id: number; reference: string; amount_cents: number } | null;
}

export function DeliveryAccrualPanel({ fyId, editable }: { fyId: number; editable: boolean }) {
  const key = ["closing", fyId, "deliveries"];
  const url = `/api/v1/fiscal-years/${fyId}/delivery-accrual`;
  const { data } = useQuery({ queryKey: key, queryFn: () => api.get<{ item: Accrual }>(url) });
  const opts = { invalidate: [["closing", fyId]] };
  const post = useAction(() => api.post<{ notices: Notice[] }>(url), opts);
  const remove = useAction(() => api.delete<{ notices: Notice[] }>(url), opts);
  const a = data?.item;
  if (!a || (!a.notes.length && !a.entry)) return null;
  return (
    <Paper withBorder p="sm">
      <Group justify="space-between" mb={4}>
        <Text fw={600} size="sm">Livraisons non facturées : factures à établir</Text>
        {editable && (a.entry
          ? <Button size="compact-sm" variant="subtle" color="brique" loading={remove.isPending} onClick={() => remove.mutate(undefined)}>
              Supprimer l'écriture {a.entry.reference}</Button>
          : <Button size="compact-sm" disabled={a.total_cents <= 0} loading={post.isPending} onClick={() => post.mutate(undefined)}>
              Passer l'écriture (<MoneyText cents={a.total_cents} size="sm" c="inherit" />)</Button>)}
      </Group>
      <Text size="xs" c="dimmed" mb="xs">Bons livrés au plus tard le dernier jour et non facturés à cette date : D 4181 (TTC) / C 70x (HT)
        {a.vat_cents ? " / C 44587 (TVA)" : ""}, extournée à l'ouverture de l'exercice suivant.</Text>
      {a.entry && <Text size="sm" mb="xs">Écriture passée : <MoneyText cents={a.entry.amount_cents} size="sm" />.</Text>}
      {a.unpriced_lines > 0 && <Alert color="paille" mb="xs">{a.unpriced_lines} ligne(s) sans prix comptée(s) à zéro : saisissez le
        prix au catalogue ou sur le bon, puis recalculez.</Alert>}
      <Table>
        <Table.Thead><Table.Tr><Table.Th>Bon</Table.Th><Table.Th>Livré le</Table.Th><Table.Th>Client</Table.Th>
          <Table.Th>Facture</Table.Th><Table.Th ta="right">HT estimé</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>
          {a.notes.map((n) => (
            <Table.Tr key={n.id}>
              <Table.Td><Anchor component={AppLink} href={`/delivery-notes/${n.id}`} size="sm" className="lv-num">{n.number}</Anchor></Table.Td>
              <Table.Td className="lv-num">{formatDate(n.delivered_on)}</Table.Td>
              <Table.Td>{n.client}</Table.Td>
              <Table.Td>{n.invoice ? <Anchor component={AppLink} href={`/sales/${n.invoice.id}`} size="sm">{n.invoice.number ?? "brouillon"}</Anchor> : "—"}</Table.Td>
              <Table.Td ta="right"><MoneyText cents={n.untaxed_cents} size="sm" /></Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      <Group justify="flex-end" gap="lg" mt="xs">
        {a.accounts.map((acc) => <Text key={acc.code} size="sm" className="lv-num">{acc.code} : <MoneyText cents={acc.untaxed_cents} size="sm" /></Text>)}
        {a.vat_cents > 0 && <Text size="sm">TVA <MoneyText cents={a.vat_cents} size="sm" /></Text>}
        <Text size="sm" fw={600}>Total <MoneyText cents={a.total_cents} size="sm" /></Text>
      </Group>
    </Paper>
  );
}

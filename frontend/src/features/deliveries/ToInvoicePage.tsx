// Ventes › Livraisons › À facturer (/delivery-notes/to-invoice) : bons livrés non facturés groupés par client (du plus
// ancien), total HT estimé, ancienneté ; par client : sélection des bons → « Facturer » ; « Facturer le mois » : une
// facture brouillon par client pour ses bons du mois choisi. Regroupement des lignes au choix (D7).
import { useState } from "react";
import { Alert, Anchor, Badge, Button, Center, Checkbox, Group, Loader, Paper, Select, Stack, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { Can } from "../../components/Can";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { formatDate } from "../../lib/format";
import { AppLink } from "../../app/navigation";
import type { Option } from "../purchases/types";
import { SALES_KEY } from "../sales/types";
import { useInvoiceNotes } from "./DeliveryNotesPage";
import { DELIVERIES_KEY, previousMonth, type StaleSummary, type ToInvoiceGroup } from "./types";

interface Response { items: ToInvoiceGroup[]; meta: { group_modes: Option[]; stale: StaleSummary } }

function monthOptions(groups: ToInvoiceGroup[]): Option[] {
  const months = new Set<string>([previousMonth()]);
  for (const g of groups) for (const n of g.notes) months.add(n.delivered_on.slice(0, 7));
  return [...months].sort().reverse().map((m) => ({
    value: m, label: new Date(`${m}-01T00:00:00`).toLocaleDateString("fr-FR", { month: "long", year: "numeric" }) }));
}

function ClientGroup({ group, mode, invoice }: { group: ToInvoiceGroup; mode: string; invoice: ReturnType<typeof useInvoiceNotes> }) {
  const [selected, setSelected] = useState<number[]>(group.notes.map((n) => n.id));
  const toggle = (id: number, on: boolean) => setSelected((s) => (on ? [...s, id] : s.filter((x) => x !== id)));
  return (
    <Paper p="md">
      <Group justify="space-between" mb="xs" wrap="wrap">
        <Group gap="xs">
          <Title order={3}><Anchor component={AppLink} href={`/entities/${group.client.id}`} inherit>{group.client.name}</Anchor></Title>
          <Text size="sm">{group.notes.length} bon(s) · <MoneyText cents={group.estimated_cents} size="sm" /> HT estimés</Text>
          {group.age_days > 30 && <Badge color="brique" variant="light">depuis {group.age_days} jours</Badge>}
          {group.missing_prices > 0 && <Badge color="paille" variant="light">{group.missing_prices} ligne(s) sans prix</Badge>}
        </Group>
        <Can><Button size="compact-sm" disabled={!selected.length} loading={invoice.pending}
          onClick={() => void invoice.run(selected, mode)}>Facturer ({selected.length})</Button></Can>
      </Group>
      <Stack gap={4}>
        {group.notes.map((n) => (
          <Group key={n.id} gap="sm" wrap="nowrap">
            <Checkbox aria-label={`Sélectionner ${n.number}`} checked={selected.includes(n.id)} onChange={(e) => toggle(n.id, e.currentTarget.checked)} />
            <Anchor component={AppLink} href={`/delivery-notes/${n.id}`} size="sm" className="lv-num" miw={110}>{n.number}</Anchor>
            <Text size="sm" className="lv-num" miw={90}>{formatDate(n.delivered_on)}</Text>
            <Text size="sm" c="dimmed" style={{ flex: 1 }}>{n.lines_count} ligne(s){n.customer_reference && ` · réf. ${n.customer_reference}`}</Text>
            <MoneyText cents={n.estimated_cents} size="sm" />
          </Group>
        ))}
      </Stack>
    </Paper>
  );
}

export default function ToInvoicePage() {
  const { data } = useQuery({ queryKey: [...DELIVERIES_KEY, "to-invoice"],
    queryFn: () => api.get<Response>("/api/v1/delivery-notes/to-invoice") });
  const [mode, setMode] = useState("auto");
  const [month, setMonth] = useState(previousMonth());
  const invoice = useInvoiceNotes();
  const billMonth = useAction(() => api.post<{ items: { id: number; client: string }[]; notices: Notice[] }>(
    "/api/v1/delivery-notes/bill-month", { month, group: mode }), { invalidate: [DELIVERIES_KEY, SALES_KEY] });
  if (!data) return <Center h={300}><Loader /></Center>;
  const groups = data.items;
  return (
    <>
      <PageHeader title="Livraisons à facturer"
        description="Bons livrés non encore repris sur une facture, par client. Une facture récapitulative ne porte que sur un mois civil."
        actions={<Button variant="default" component={AppLink} href="/delivery-notes/">Bons de livraison</Button>} />
      {invoice.splitAlert}
      <Paper p="md" mb="md">
        <Group align="flex-end" wrap="wrap">
          <Select label="Lignes de la facture" data={data.meta.group_modes} value={mode} allowDeselect={false}
            onChange={(v) => setMode(v ?? "auto")} w={320} />
          <Can>
            <Select label="Mois" data={monthOptions(groups)} value={month} allowDeselect={false} onChange={(v) => setMonth(v ?? previousMonth())} w={180} />
            <Button variant="default" loading={billMonth.isPending} onClick={() => billMonth.mutate(undefined)}>Facturer le mois</Button>
          </Can>
        </Group>
        <Text size="sm" c="dimmed" mt="xs">« Facturer le mois » prépare une facture brouillon par client ; relisez-les puis émettez-les depuis Ventes.</Text>
      </Paper>
      {billMonth.data && billMonth.data.items.length > 0 && (
        <Alert color="ardoise" mb="md" title="Factures préparées">
          <Group gap="xs">{billMonth.data.items.map((s) => <Anchor key={s.id} component={AppLink} href={`/sales/${s.id}`} size="sm">{s.client}</Anchor>)}</Group>
        </Alert>
      )}
      {groups.length === 0
        ? <Paper p="xl"><Text c="dimmed" ta="center">Tous les bons livrés sont facturés.</Text></Paper>
        : <Stack>{groups.map((g) => <ClientGroup key={g.client.id} group={g} mode={mode} invoice={invoice} />)}</Stack>}
    </>
  );
}

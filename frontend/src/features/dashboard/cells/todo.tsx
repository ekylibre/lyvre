// Cellules « À traiter », échéancier de la semaine et livraisons à faire (lot TB1).
import { Anchor, Group, Paper, Text, Title } from "@mantine/core";
import { AppLink } from "../../../app/navigation";
import { IconTile } from "../../../components/IconTile";
import { AgendaWeekCard } from "../../agenda/AgendaWeekCard";
import { AttentionCard, type AgentCounts } from "./AttentionCard";
import { CellSkeleton } from "./StatTile";
import type { CellProps } from "./types";
import { useCell } from "./useCell";

interface Todo {
  agent: AgentCounts | null; drafts: number; overdue: { count: number; cents: number } | null;
  deliveries: { count: number; estimated_cents: number } | null;
}

export function TodoCell({ cell, fyId }: CellProps) {
  const { data, error, isPending } = useCell<Todo>(cell, fyId);
  if (error) throw error;
  if (isPending) return <CellSkeleton h={160} />;
  const todo = data?.data;
  if (!todo) return null;
  return <AttentionCard agent={todo.agent} deliveries={todo.deliveries} drafts={todo.drafts} overdue={todo.overdue} />;
}

export function AgendaWeekCell() {
  return <AgendaWeekCard />;
}

export function DeliveriesTodoCell({ cell, fyId }: CellProps) {
  const { data, error, isPending } = useCell<{ orders: number; late: number }>(cell, fyId);
  if (error) throw error;
  if (isPending) return <CellSkeleton />;
  const d = data?.data;
  if (!d) return null;
  return (
    <Paper p="md" h="100%">
      <Group justify="space-between" mb="sm" wrap="nowrap">
        <Group gap="xs" wrap="nowrap"><IconTile icon="truck" size={28} /><Title order={2} size="h3">Livraisons à faire</Title></Group>
        <Anchor component={AppLink} href="/customer-orders/to-deliver" size="sm">Commandes à livrer</Anchor>
      </Group>
      <Text size="sm">{d.orders ? `${d.orders} commande(s) à livrer` : "Aucune commande à livrer."}</Text>
      {d.late > 0 && <Text size="sm" c="var(--lv-brique-ink)">{d.late} en retard sur la date souhaitée</Text>}
    </Paper>
  );
}

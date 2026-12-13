// Suivi du budget de l'exercice (déplacé de DashboardPage, lot TB1) : masqué sans budget saisi.
import { Anchor, Group, Paper, SimpleGrid, Stack, Text, Title } from "@mantine/core";
import { AppLink } from "../../../app/navigation";
import { MoneyText } from "../../../components/Money";
import { formatDate } from "../../../lib/format";
import { RateBar, useTracking } from "../../budget/BudgetTrackingPage";

export function BudgetCard({ fyId }: { fyId: number }) {
  const { data } = useTracking(String(fyId));
  if (!data || data.rows.every((r) => r.unbudgeted)) return null;
  const parts = [{ kind: "expense", title: "Charges" }, { kind: "income", title: "Produits" }] as const;
  return (
    <Paper p="md" h="100%">
      <Group justify="space-between" mb="xs">
        <Title order={2} size="h3">Budget au {formatDate(data.as_of)}</Title>
        <Anchor component={AppLink} href={`/budget/tracking?fiscal_year_id=${fyId}`} size="sm">Suivi détaillé</Anchor>
      </Group>
      <SimpleGrid cols={{ base: 1, sm: 2 }}>
        {parts.map((p) => {
          const s = data.summary[p.kind];
          const gap = s.actual_cents - s.planned_to_date_cents;
          const rate = s.planned_to_date_cents ? Math.round((s.actual_cents / s.planned_to_date_cents) * 1000) / 10 : null;
          return (
            <Stack key={p.kind} gap={4}>
              <Text size="sm" c="dimmed">{p.title} réalisées / prévues à date</Text>
              <Text className="lv-num" fw={500}><MoneyText cents={s.actual_cents} /> / <MoneyText cents={s.planned_to_date_cents} /></Text>
              <RateBar row={{ kind: p.kind, rate, gap_cents: gap }} />
            </Stack>
          );
        })}
      </SimpleGrid>
    </Paper>
  );
}

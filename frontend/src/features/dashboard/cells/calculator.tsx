// Cellule « calculette » (lot TB4, design § 5) : 1 ou 2 chiffres du résultat, sur les données de la structure
// (groupe A) ou sur la dernière simulation (B, C) ; échéance des calculettes réglementaires avec son ton (lichen > 90 j,
// paille ≤ 90 j, brique dépassée) ; donnée manquante ou première simulation à faire : message et lien.
import { Badge, Group, Paper, Stack, Text } from "@mantine/core";
import { AppLink } from "../../../app/navigation";
import { IconTile } from "../../../components/IconTile";
import { formatDate } from "../../../lib/format";
import { Tile } from "./indicators";
import type { CellProps } from "./types";

interface CalculatorData {
  code: string; title: string; group: "A" | "B" | "C"; link: string;
  status: "ok" | "missing" | "empty" | "error"; message: string | null;
  headline: { label: string; value: string }[]; due: string | null; tone: "lichen" | "paille" | "brique" | null;
  at: string | null; simulated?: boolean; warning?: string | null;
}

const LINKS: Record<CalculatorData["status"], string> = {
  ok: "Ouvrir la calculette", missing: "Compléter", empty: "Faire un premier calcul", error: "Ouvrir la calculette",
};

function dueText(d: CalculatorData): string {
  if (!d.due) return "";
  return d.tone === "brique" ? `Échéance dépassée (${formatDate(d.due)})` : `Échéance le ${formatDate(d.due)}`;
}

export function CalculatorCell(props: CellProps) {
  return <Tile<CalculatorData> {...props} render={(d) => (
    <Paper p="md" h="100%" data-status={d.status}>
      <Group gap="xs" wrap="nowrap" mb={6}>
        <IconTile icon="calculator" size={28} />
        <Text size="sm" c="dimmed" lineClamp={1}>{d.title}</Text>
      </Group>
      {d.status === "ok" ? (
        <Stack gap={2}>
          {d.headline.map((h) => (
            <Group key={h.label} gap={6} wrap="nowrap" align="baseline">
              <Text className="lv-num" fz={d.headline.length > 1 ? 20 : 28} fw={500}>{h.value}</Text>
              <Text size="xs" c="dimmed" lineClamp={1}>{h.label}</Text>
            </Group>
          ))}
          {d.tone && <Badge mt={4} variant="light" color={d.tone} w="fit-content">{dueText(d)}</Badge>}
        </Stack>
      ) : (
        <Text size="sm">{d.status === "empty" ? "Aucune simulation enregistrée." : d.message}</Text>
      )}
      <Group justify="space-between" mt={6} gap="xs">
        <Text size="xs" c="dimmed">
          {d.status !== "ok" ? "" : d.simulated ? `Dernière simulation du ${formatDate(d.at)}` : "Calculé sur vos données"}
        </Text>
        <AppLink href={d.link} className="lv-fn-link">{LINKS[d.status]}</AppLink>
      </Group>
    </Paper>)} />;
}

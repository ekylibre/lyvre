// Tuile d'indicateur et carte de graphique du tableau de bord (déplacées de DashboardPage, lot TB1).
import type { ReactNode } from "react";
import { Group, Paper, Skeleton, Text, Title } from "@mantine/core";
import { IconTile } from "../../../components/IconTile";

export function StatTile({ label, children, meta, icon }: { label: string; children: ReactNode; meta?: string; icon?: string }) {
  return (
    <Paper p="md" h="100%">
      <Group gap="xs" wrap="nowrap" mb={2}>{icon && <IconTile icon={icon} size={28} />}<Text size="sm" c="dimmed">{label}</Text></Group>
      <Text className="lv-num" fz={28} lh="34px" fw={500}>{children}</Text>
      {meta && <Text size="sm" c="dimmed">{meta}</Text>}
    </Paper>
  );
}

export function ChartCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Paper p="md" h="100%">
      <Title order={2} size="h3" mb="sm">{title}</Title>
      {children}
    </Paper>
  );
}

/** Squelette d'une cellule pendant le chargement de ses données (hauteur de la tuile ou du graphique). */
export function CellSkeleton({ h = 110 }: { h?: number }) {
  return <Skeleton h={h} radius="md" aria-label="Chargement" />;
}

// « Ajouter une cellule » (lot TB2, design § 8.2) : catalogue des cellules disponibles pour la structure et le rôle,
// groupé par famille, avec une description et une pastille « Nouveau » pour les cellules apparues depuis la dernière
// version vue par l'utilisateur. Famille Calculettes (lot TB4) : une entrée par calculette, rangée par catégorie, avec
// ce que la cellule affichera (données de la structure, échéance ou dernière simulation).
import type { ReactNode } from "react";
import { Badge, Button, Card, Drawer, Group, Stack, Text, Title } from "@mantine/core";
import { Plus } from "lucide-react";
import type { CatalogEntry, Option } from "../cells/types";
import { useSettingsOptions } from "./CellSettingsModal";
import { isNewer } from "./draft";

const FAMILIES: [string, string][] = [
  ["todo", "À traiter"], ["agenda", "Échéancier"], ["indicators", "Indicateurs"], ["charts", "Graphiques"],
  ["calculators", "Calculettes"],
];

const KINDS: Record<NonNullable<Option["kind"]>, string> = {
  A: "Calculée sur vos données", B: "Échéance réglementaire, sur votre dernière simulation", C: "Votre dernière simulation",
};

type OnAdd = (entry: CatalogEntry, settings?: Record<string, unknown>) => void;

function Row({ label, description, badges, full, onAdd }: {
  label: string; description: string; badges: ReactNode; full: boolean; onAdd: () => void;
}) {
  return (
    <Card withBorder padding="sm">
      <Group justify="space-between" wrap="nowrap" align="flex-start">
        <div>
          <Group gap={6}><Text fw={600} size="sm">{label}</Text>{badges}</Group>
          <Text size="xs" c="dimmed">{description}</Text>
        </div>
        <Button size="compact-sm" variant="light" leftSection={<Plus size={14} aria-hidden />} disabled={full}
          aria-label={`Ajouter « ${label} »`} onClick={onAdd}>
          Ajouter
        </Button>
      </Group>
    </Card>
  );
}

function Calculators({ entry, opened, seen, used, full, onAdd }: {
  entry: CatalogEntry; opened: boolean; seen?: string; used: Set<string>; full: boolean; onAdd: OnAdd;
}) {
  const { data, isPending } = useSettingsOptions(opened);
  if (isPending) return <Text size="sm" c="dimmed">Chargement des calculettes…</Text>;
  const tools = data?.calculators ?? [];
  const groups = [...new Set(tools.map((t) => t.group ?? ""))];
  return (
    <Stack gap="md">
      {groups.map((group) => (
        <section key={group} aria-label={group}>
          <Text size="xs" fw={600} tt="uppercase" c="dimmed" mb={4}>{group}</Text>
          <Stack gap="xs">
            {tools.filter((t) => (t.group ?? "") === group).map((tool) => (
              <Row key={tool.value} label={tool.label} description={tool.kind ? KINDS[tool.kind] : entry.description} full={full}
                onAdd={() => onAdd(entry, { code: tool.value })}
                badges={<>
                  {isNewer(entry.since, seen) && <Badge size="xs" color="lichen" variant="filled">Nouveau</Badge>}
                  {used.has(`calculator:${tool.value}`) && <Badge size="xs" variant="light" color="gray">déjà affichée</Badge>}
                </>} />
            ))}
          </Stack>
        </section>
      ))}
    </Stack>
  );
}

export function AddCellDrawer({ opened, catalog, seen, used, full, onAdd, onClose }: {
  opened: boolean; catalog: CatalogEntry[]; seen?: string; used: Set<string>; full: boolean;
  onAdd: OnAdd; onClose: () => void;
}) {
  return (
    <Drawer opened={opened} onClose={onClose} position="right" size="md" title="Ajouter une cellule">
      {full && <Text size="sm" c="var(--lv-brique-ink)" mb="sm">Le tableau compte déjà 30 cellules : retirez-en une d'abord.</Text>}
      <Stack gap="lg">
        {FAMILIES.map(([family, title]) => {
          const entries = catalog.filter((e) => e.family === family);
          if (!entries.length) return null;
          return (
            <section key={family} aria-label={title}>
              <Title order={3} size="h5" mb="xs">{title}</Title>
              <Stack gap="xs">
                {entries.map((entry) => entry.key === "calculator" ? (
                  <Calculators key={entry.key} entry={entry} opened={opened} seen={seen} used={used} full={full} onAdd={onAdd} />
                ) : (
                  <Row key={entry.key} label={entry.label} description={entry.description} full={full}
                    onAdd={() => onAdd(entry)}
                    badges={<>
                      {isNewer(entry.since, seen) && <Badge size="xs" color="lichen" variant="filled">Nouveau</Badge>}
                      {used.has(entry.key) && <Badge size="xs" variant="light" color="gray">déjà affichée</Badge>}
                    </>} />
                ))}
              </Stack>
            </section>
          );
        })}
      </Stack>
    </Drawer>
  );
}

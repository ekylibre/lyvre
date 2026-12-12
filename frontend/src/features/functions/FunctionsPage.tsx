// « Toutes les fonctions » (lot MN1, design_tableau_de_bord_parametrable.md § 8.3) : l'arbre complet du menu en cartes
// (une par menu, pastille d'icône), une recherche par mot (accents ignorés, comme la palette Ctrl+K) et une épingle
// par entrée pour l'ajouter aux favoris de la barre latérale (FR-10).
import { useMemo, useState } from "react";
import { ActionIcon, Card, Group, SimpleGrid, Stack, Text, TextInput, Title, Tooltip } from "@mantine/core";
import { Pin, PinOff, Search } from "lucide-react";
import { navLinks, useCurrentSession, useNavFavorites, type NavLink, type NavMenu } from "../../api/session";
import { AppLink } from "../../app/navigation";
import { NavIcon } from "../../app/navIcons";
import { IconTile } from "../../components/IconTile";
import { PageHeader } from "../../components/PageHeader";

const fold = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

type Entry = NavLink & { trail: string[] };

/** Entrées d'un menu, groupées par sous-menu de 3e niveau (titre vide : directement sous le menu). */
function sections(menu: NavMenu, entries: Entry[]): { title: string; entries: Entry[] }[] {
  if (menu.url) return [{ title: "", entries }];
  const out: { title: string; entries: Entry[] }[] = [];
  for (const entry of entries) {
    const title = entry.trail.slice(1).join(" › ");
    const last = out[out.length - 1];
    if (last && last.title === title) last.entries.push(entry);
    else out.push({ title, entries: [entry] });
  }
  return out;
}

function EntryRow({ entry, pinned, canPin, onToggle }: {
  entry: Entry; pinned: boolean; canPin: boolean; onToggle: (key: string) => void;
}) {
  const label = pinned ? `Retirer « ${entry.label} » des favoris` : `Épingler « ${entry.label} » dans le menu`;
  return (
    <Group gap="xs" wrap="nowrap" justify="space-between" mih={36}>
      <AppLink href={entry.url} className="lv-fn-link">
        <NavIcon name={entry.icon} size={16} />
        <Text size="sm" component="span">{entry.label}</Text>
      </AppLink>
      {canPin && (
        <Tooltip label={pinned ? "Retirer des favoris" : "Épingler dans le menu"}>
          <ActionIcon variant={pinned ? "light" : "subtle"} color={pinned ? "lichen" : "gray"} aria-label={label}
            aria-pressed={pinned} onClick={() => onToggle(entry.key)}>
            {pinned ? <PinOff size={16} aria-hidden /> : <Pin size={16} aria-hidden />}
          </ActionIcon>
        </Tooltip>
      )}
    </Group>
  );
}

export default function FunctionsPage() {
  const session = useCurrentSession();
  const { favorites, toggle } = useNavFavorites();
  const [query, setQuery] = useState("");
  const canPin = !!session.nav_essential;   // livreur : pas de menu réduit, donc pas de favoris
  const menus = useMemo(() => session.nav.map((menu) => ({ menu, entries: navLinks([menu]) })), [session.nav]);
  const q = fold(query.trim());
  const visible = menus
    .map(({ menu, entries }) => ({
      menu,
      entries: q ? entries.filter((e) => fold(`${e.label} ${e.trail.join(" ")}`).includes(q)) : entries,
    }))
    .filter(({ entries }) => entries.length > 0);

  return (
    <>
      <PageHeader title="Toutes les fonctions" icon={<IconTile icon="layout-grid" />}
        description={canPin ? "Toutes les pages de Lyvre pour cette structure. Épinglez celles que vous utilisez souvent : elles s'ajoutent au menu, sous « Favoris »."
          : "Toutes les pages de Lyvre auxquelles vous avez accès."} />
      <TextInput mb="lg" maw={420} leftSection={<Search size={16} aria-hidden />} placeholder="Rechercher une fonction (ex. emprunts, TVA…)"
        aria-label="Rechercher une fonction" value={query} onChange={(e) => setQuery(e.currentTarget.value)} />
      {visible.length === 0 && <Text c="dimmed">Aucune fonction ne correspond à « {query} ».</Text>}
      <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
        {visible.map(({ menu, entries }) => (
          <Card key={menu.key} withBorder>
            <Group gap="sm" mb="sm" wrap="nowrap">
              <IconTile icon={menu.icon} pictogram={menu.pictogram} size={36} />
              <Title order={3} size="h4">{menu.label}</Title>
            </Group>
            <Stack gap={2}>
              {sections(menu, entries).map((section) => (
                <div key={section.title || "_"}>
                  {section.title && <Text size="xs" c="dimmed" fw={600} mt="xs" mb={2}>{section.title}</Text>}
                  {section.entries.map((entry) => (
                    <EntryRow key={entry.key} entry={entry} pinned={favorites.includes(entry.key)} canPin={canPin}
                      onToggle={toggle} />
                  ))}
                </div>
              ))}
            </Stack>
          </Card>
        ))}
      </SimpleGrid>
    </>
  );
}

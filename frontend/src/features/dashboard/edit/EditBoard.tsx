// Grille modifiable du tableau de bord (lot TB2, design § 8.2) : chaque cellule garde ses données, surmontée d'une
// barre (poignée de déplacement, ↑ ↓, taille, réglages, retirer). Glisser-déposer par dnd-kit (pointeur, toucher et
// clavier, annonces en français, NFR-3) ; les boutons ↑ ↓ restent pour le mobile (récit 8).
import { useState, type CSSProperties } from "react";
import {
  DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors, type Announcements, type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext, rectSortingStrategy, sortableKeyboardCoordinates, useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ActionIcon, Group, Paper, SegmentedControl, Text, Tooltip } from "@mantine/core";
import { ArrowDown, ArrowUp, GripVertical, Settings2, X } from "lucide-react";
import { CELLS, CellBoundary } from "../cells/registry";
import type { CatalogEntry, CellSize, LayoutCell } from "../cells/types";
import { CellSettingsModal, cellName, useSettingsOptions } from "./CellSettingsModal";
import { SIZE_LABELS, SIZE_NAMES, moveCell, removeCell, resizeCell, updateSettings } from "./draft";

interface Props {
  cells: LayoutCell[];
  catalog: CatalogEntry[];
  fyId: number;
  onChange: (cells: LayoutCell[]) => void;
}

function SortableCell({ cell, entry, title, index, count, fyId, onMove, onResize, onSettings, onRemove }: {
  cell: LayoutCell; entry: CatalogEntry; title: string; index: number; count: number; fyId: number;
  onMove: (to: number) => void; onResize: (size: CellSize) => void; onSettings: () => void; onRemove: () => void;
}) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({ id: cell.id });
  const Cell = CELLS[cell.type];
  const style: CSSProperties = { transform: CSS.Translate.toString(transform), transition, zIndex: isDragging ? 2 : undefined };
  const name = `« ${title} »`;
  return (
    <div ref={setNodeRef} style={style} className="lv-cell lv-cell-editing" data-cell={cell.type} data-size={cell.size}
      data-dragging={isDragging || undefined}>
      <Paper className="lv-cell-toolbar" px={6} py={4} mb={6} withBorder>
        <Group gap={4} wrap="nowrap" justify="space-between">
          <Group gap={4} wrap="nowrap" miw={0}>
            <ActionIcon ref={setActivatorNodeRef} variant="subtle" color="gray" aria-label={`Déplacer ${name}`}
              className="lv-cell-handle" {...attributes} {...listeners}>
              <GripVertical size={16} aria-hidden />
            </ActionIcon>
            <Text size="sm" fw={600} truncate>{title}</Text>
          </Group>
          <Group gap={2} wrap="nowrap">
            <ActionIcon variant="subtle" color="gray" aria-label={`Monter ${name}`} disabled={index === 0} onClick={() => onMove(index - 1)}>
              <ArrowUp size={16} aria-hidden />
            </ActionIcon>
            <ActionIcon variant="subtle" color="gray" aria-label={`Descendre ${name}`} disabled={index === count - 1}
              onClick={() => onMove(index + 1)}>
              <ArrowDown size={16} aria-hidden />
            </ActionIcon>
            {entry.sizes.length > 1 && (
              <SegmentedControl size="xs" aria-label={`Taille de ${name}`} value={cell.size}
                onChange={(v) => onResize(v as CellSize)}
                data={entry.sizes.map((s) => ({ value: s, label: <span title={`Taille ${SIZE_NAMES[s]}`}>{SIZE_LABELS[s]}</span> }))} />
            )}
            {Object.keys(entry.settings_schema).length > 0 && (
              <Tooltip label="Réglages">
                <ActionIcon variant="subtle" color="gray" aria-label={`Réglages de ${name}`} onClick={onSettings}>
                  <Settings2 size={16} aria-hidden />
                </ActionIcon>
              </Tooltip>
            )}
            <Tooltip label="Retirer">
              <ActionIcon variant="subtle" color="red" aria-label={`Retirer ${name}`} onClick={onRemove}>
                <X size={16} aria-hidden />
              </ActionIcon>
            </Tooltip>
          </Group>
        </Group>
      </Paper>
      {/* Données affichées telles quelles, sans clic possible pendant la modification. */}
      <div className="lv-cell-preview" inert>
        {Cell ? <CellBoundary><Cell cell={cell} fyId={fyId} /></CellBoundary>
          : <Paper p="md"><Text size="sm" c="dimmed">{entry.description}</Text></Paper>}
      </div>
    </div>
  );
}

export function EditBoard({ cells, catalog, fyId, onChange }: Props) {
  const [editing, setEditing] = useState<string | null>(null);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const entries = new Map(catalog.map((e) => [e.key, e]));
  // Cellules dont le type n'est plus au catalogue : ignorées (NFR-4), comme à l'affichage.
  const shown = cells.filter((c) => entries.has(c.type));
  const { data: options } = useSettingsOptions(cells.some((c) => c.type === "calculator"));
  const label = (id: string | number) => {
    const cell = cells.find((c) => c.id === id);
    return cell ? `« ${cellName(cell, entries.get(cell.type), options)} »` : "la cellule";
  };
  const position = (id: string | number | undefined) => cells.findIndex((c) => c.id === id) + 1;
  const announcements: Announcements = {
    onDragStart: ({ active }) => `Cellule ${label(active.id)} saisie, position ${position(active.id)} sur ${cells.length}.`,
    onDragOver: ({ active, over }) => over ? `${label(active.id)} au-dessus de la position ${position(over.id)}.` : `${label(active.id)} hors du tableau.`,
    onDragEnd: ({ active, over }) => over ? `${label(active.id)} déposée en position ${position(over.id)}.` : `${label(active.id)} reposée.`,
    onDragCancel: ({ active }) => `Déplacement de ${label(active.id)} annulé.`,
  };
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return;
    onChange(moveCell(cells, cells.findIndex((c) => c.id === active.id), cells.findIndex((c) => c.id === over.id)));
  };
  const editingCell = cells.find((c) => c.id === editing);
  return (
    <>
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}
        accessibility={{
          announcements,
          screenReaderInstructions: { draggable: "Pour déplacer la cellule, appuyez sur Espace, utilisez les flèches, puis Espace pour la déposer ou Échap pour annuler." },
        }}>
        <SortableContext items={shown.map((c) => c.id)} strategy={rectSortingStrategy}>
          <div className="lv-dashboard-grid lv-dashboard-editing">
            {shown.map((cell) => (
              <SortableCell key={cell.id} cell={cell} entry={entries.get(cell.type)!} fyId={fyId}
                title={cellName(cell, entries.get(cell.type), options)}
                index={cells.indexOf(cell)} count={cells.length}
                onMove={(to) => onChange(moveCell(cells, cells.indexOf(cell), to))}
                onResize={(size) => onChange(resizeCell(cells, cell.id, size))}
                onSettings={() => setEditing(cell.id)}
                onRemove={() => onChange(removeCell(cells, cell.id))} />
            ))}
          </div>
        </SortableContext>
      </DndContext>
      {editingCell && (
        <CellSettingsModal cell={editingCell} entry={entries.get(editingCell.type)!} onClose={() => setEditing(null)}
          onSave={(settings) => { onChange(updateSettings(cells, editingCell.id, settings)); setEditing(null); }} />
      )}
    </>
  );
}

// Issue #3 (PA2) : dépôt groupé de pièces, appariées par PieceRef ; écran de contrôle avant rattachement.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { renderWithProviders } from "../../test/render";

const cand = (id: number, reference: string) => ({ id, reference, entry_date: "2025-03-15", journal: "AC", description: "Facture" });
const PLAN = {
  counts: { matched: 1, ambiguous: 1, orphan: 1, duplicate: 0, invalid: 1 }, problems: [],
  items: [
    { name: "F123.pdf", size: 10, token: "t1", status: "matched", entry_id: 1, candidates: [cand(1, "F123")], message: null },
    { name: "F200.pdf", size: 10, token: "t2", status: "ambiguous", entry_id: null, candidates: [cand(2, "F200"), cand(3, "F200")], message: null },
    { name: "X.pdf", size: 10, token: "t3", status: "orphan", entry_id: null, candidates: [], message: null },
    { name: "note.txt", size: 5, token: null, status: "invalid", entry_id: null, candidates: [], message: "Type de fichier non accepté : PDF, JPEG ou PNG." },
  ],
};
let posted: unknown[];

vi.mock("../../api/upload", () => ({ upload: async () => PLAN }));
const { BulkPieces } = await import("./BulkPieces");
const fileInput = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;

beforeEach(() => {
  posted = [];
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    if (init.method === "POST") posted.push({ url: String(input), body: JSON.parse(init.body as string) });
    return Promise.resolve(new Response(JSON.stringify({ attached: 2, skipped: 0, errors: [], notices: [] }), { status: 200 }));
  }) as typeof fetch);
});
afterEach(() => vi.restoreAllMocks());

describe("dépôt groupé de pièces", () => {
  it("apparie, fait choisir l'écriture d'une pièce ambiguë, puis rattache", async () => {
    const user = userEvent.setup();
    const done = vi.fn();
    renderWithProviders(<BulkPieces fyId={7} onDone={done} />);
    await user.upload(fileInput(), new File(["%PDF"], "pieces.zip", { type: "application/zip" }));
    expect(await screen.findByText("note.txt")).toBeInTheDocument();
    expect(screen.getByText("Type de fichier non accepté : PDF, JPEG ou PNG.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rattacher (1)" })).toBeInTheDocument();
    await user.click(screen.getByRole("combobox", { name: "Écriture de F200.pdf" }));
    await user.click((await screen.findAllByRole("option"))[1]);
    await user.click(screen.getByRole("button", { name: "Rattacher (2)" }));
    await waitFor(() => expect(posted).toEqual([{ url: "/api/v1/fiscal-years/7/attachments/attach",
      body: { items: [{ token: "t1", entry_id: 1 }, { token: "t2", entry_id: 3 }] } }]));
    expect(done).toHaveBeenCalled();
  });
});

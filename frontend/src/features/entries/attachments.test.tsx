// Issue #3 : pièces justificatives d'une écriture (liste, pièces liées, retrait tracé avec motif).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { renderWithProviders } from "../../test/render";
import { EntryAttachments } from "./EntryAttachments";

type Call = { method: string; url: string; body: any }; // eslint-disable-line @typescript-eslint/no-explicit-any
let calls: Call[];
const json = (status: number, body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status }));

const PIECE = { id: 9, name: "F123.pdf", mime: "application/pdf", size: 20480, sha256: "a".repeat(64), source: "upload",
  created_at: "2026-03-05T10:00:00", created_by: "tresorier@asso.fr", removed: false, removed_at: null, removed_by: null,
  removed_reason: null, url: "/api/v1/entries/5/attachments/9/file" };

beforeEach(() => {
  calls = [];
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    calls.push({ method: init.method ?? "GET", url, body: init.body ? JSON.parse(init.body as string) : undefined });
    if (url === "/api/v1/entries/5/attachments") return json(200, { items: [PIECE], exempt: false,
      linked: [{ origin: "Facture d'achat FA-12", name: "fa-12.pdf", url: "/purchases/3/attachment", origin_url: "/purchases/3" }] });
    if (url === "/api/v1/entries/5/attachments/9/remove") return json(200, { items: [], linked: [], exempt: false, notices: [] });
    return json(404, {});
  }) as typeof fetch);
});
afterEach(() => vi.restoreAllMocks());

describe("pièces d'une écriture", () => {
  it("liste les pièces jointes et liées, retire avec un motif", async () => {
    const user = userEvent.setup();
    renderWithProviders(<EntryAttachments entryId={5} reference="BQ-2026-0005" />);
    expect(await screen.findByRole("link", { name: "F123.pdf" })).toHaveAttribute("href", PIECE.url);
    expect(screen.getByText(/par tresorier@asso.fr/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Facture d'achat FA-12" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Joindre des pièces à l'écriture BQ-2026-0005" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retirer" }));
    await user.type(await screen.findByLabelText(/Motif du retrait/), "Doublon");
    await user.click(screen.getByRole("button", { name: "Retirer la pièce" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")).toMatchObject(
      { url: "/api/v1/entries/5/attachments/9/remove", body: { reason: "Doublon" } }));
  });
});

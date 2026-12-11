// Configuration › Structure, libre-service de l'administrateur de la structure : passage en partie double (asso, agri,
// irréversible ici) et sauvegarde .zip ; rien pour le trésorier.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import type { Session } from "../../api/session";
import { StructureAdminPanel } from "./StructureAdminPanel";

const admin = (chart: string, bookkeeping: "simple" | "double"): Session => ({ ...TEST_SESSION, role: "admin",
  permissions: { write: true, instance_admin: true }, instance: { ...TEST_SESSION.instance!, chart, bookkeeping } });

afterEach(() => vi.restoreAllMocks());

describe("Structure : tenue et sauvegarde", () => {
  it("rien pour le trésorier", () => {
    renderWithProviders(<StructureAdminPanel backupAvailable />,
      { session: { ...TEST_SESSION, instance: { ...TEST_SESSION.instance!, bookkeeping: "simple" } } });
    expect(screen.queryByRole("button", { name: "Passer en partie double" })).not.toBeInTheDocument();
    expect(screen.queryByText("Télécharger une sauvegarde")).not.toBeInTheDocument();
  });

  it("micro-BA en tenue simplifiée : confirmation irréversible puis passage en partie double", async () => {
    const fetch = vi.spyOn(globalThis, "fetch").mockImplementation((() => Promise.resolve(new Response(
      JSON.stringify({ bookkeeping: "double", notices: [] }), { status: 200 }))) as typeof globalThis.fetch);
    renderWithProviders(<StructureAdminPanel backupAvailable />, { session: admin("agri", "simple") });
    expect(screen.getByRole("link", { name: "Télécharger une sauvegarde" })).toHaveAttribute("href", "/api/v1/organization/backup");
    await userEvent.click(screen.getByRole("button", { name: "Passer en partie double" }));
    const dialog = await screen.findByRole("dialog", { name: "Passer en partie double ?" });
    expect(within(dialog).getByText(/irréversible/)).toBeInTheDocument();
    expect(within(dialog).getByText(/le régime ne change pas/)).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Passer en partie double" }));
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    const [url, init] = fetch.mock.calls[0];
    expect(String(url)).toBe("/api/v1/organization/double-entry");
    expect(init?.method).toBe("POST");
  });

  it("SCI : pas de bouton de passage (pas de tenue simplifiée)", () => {
    renderWithProviders(<StructureAdminPanel backupAvailable />, { session: admin("sci", "simple") });
    expect(screen.queryByRole("button", { name: "Passer en partie double" })).not.toBeInTheDocument();
  });

  it("déjà en partie double : pas de bouton de passage ; sauvegarde indisponible signalée", () => {
    renderWithProviders(<StructureAdminPanel backupAvailable={false} />, { session: admin("asso", "double") });
    expect(screen.queryByRole("button", { name: "Passer en partie double" })).not.toBeInTheDocument();
    expect(screen.getByText(/Sauvegarde non disponible/)).toBeInTheDocument();
  });
});

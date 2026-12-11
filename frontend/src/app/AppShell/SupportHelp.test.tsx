import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import { mailtoAddress, SupportHelp } from "./SupportHelp";

const HELP = "mailto:support-staging@ekylibre.com";

afterEach(() => vi.restoreAllMocks());

function reply(status: number, body: unknown) {
  return vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

async function fillAndSend() {
  await userEvent.click(screen.getByRole("button", { name: "Aide de la recette" }));
  await userEvent.type(await screen.findByRole("textbox", { name: "Objet" }), "Import FEC");
  await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "L'import échoue.");
  await userEvent.click(screen.getByRole("button", { name: "Envoyer" }));
}

describe("SupportHelp", () => {
  it("formulaire : envoie objet, message, page et clé d'idempotence, puis le numéro de la demande", async () => {
    const fetchMock = reply(201, { ticket_number: "31007" });
    renderWithProviders(<SupportHelp helpUrl={HELP} form label="Aide de la recette" />);
    await userEvent.click(screen.getByRole("button", { name: "Aide de la recette" }));
    expect(screen.getByRole("button", { name: "Envoyer" })).toBeDisabled();          // champs vides
    await userEvent.type(screen.getByRole("textbox", { name: "Objet" }), "Import FEC");
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "L'import échoue.");
    await userEvent.click(screen.getByRole("button", { name: "Envoyer" }));
    expect(await screen.findByText("Demande n° 31007 envoyée, la réponse arrivera par e-mail.")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/support/tickets");
    const body = JSON.parse(String(init?.body));
    expect(body).toMatchObject({ subject: "Import FEC", message: "L'import échoue.", page_url: window.location.href });
    expect(body.request_id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(body).not.toHaveProperty("issuer");
    expect(body).not.toHaveProperty("farm_id");
  });

  it("envoi désactivé pendant l'envoi", async () => {
    vi.spyOn(globalThis, "fetch").mockReturnValue(new Promise(() => {}));
    renderWithProviders(<SupportHelp helpUrl={HELP} form label="Aide de la recette" />);
    await fillAndSend();
    await waitFor(() => expect(screen.getByRole("button", { name: "Envoyer" })).toBeDisabled());
  });

  it("support indisponible (503) : message et adresse du support en clair", async () => {
    reply(503, { error: { code: "support_unavailable", message: "Le support est momentanément indisponible.",
      help_url: HELP } });
    renderWithProviders(<SupportHelp helpUrl={HELP} form label="Aide de la recette" />);
    await fillAndSend();
    expect(await screen.findByRole("alert")).toHaveTextContent("momentanément indisponible");
    expect(screen.getByText("support-staging@ekylibre.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copier" })).toBeInTheDocument();
  });

  it("support pas encore prêt (409) : message lisible, sans repli", async () => {
    reply(409, { error: { code: "support_not_ready", message: "Le support de cette ferme n'est pas encore prêt." } });
    renderWithProviders(<SupportHelp helpUrl={HELP} form label="Aide de la recette" />);
    await fillAndSend();
    expect(await screen.findByRole("alert")).toHaveTextContent("pas encore prêt");
    expect(screen.queryByText("support-staging@ekylibre.com")).not.toBeInTheDocument();
  });

  it("sans formulaire : lien mailto dans le même onglet et adresse en clair", () => {
    renderWithProviders(<SupportHelp helpUrl={HELP} label="Aide de la recette" />);
    const link = screen.getByRole("link", { name: "Aide de la recette" });
    expect(link).toHaveAttribute("href", HELP);
    expect(link).not.toHaveAttribute("target");
    expect(screen.getByText("support-staging@ekylibre.com")).toBeInTheDocument();
  });

  it("ni formulaire ni lien : rien", () => {
    renderWithProviders(<SupportHelp />);
    expect(screen.queryByText("Aide")).not.toBeInTheDocument();
  });

  it("libellé par défaut « Aide » (production) : formulaire titré « Aide »", async () => {
    renderWithProviders(<SupportHelp helpUrl={HELP} form />);
    await userEvent.click(screen.getByRole("button", { name: "Aide" }));
    expect(await screen.findByRole("dialog", { name: "Aide" })).toBeInTheDocument();
    expect(screen.queryByText(/recette/i)).not.toBeInTheDocument();
  });

  it("sans l'adresse en clair (en-tête) : lien seul", () => {
    renderWithProviders(<SupportHelp helpUrl={HELP} showAddress={false} />);
    expect(screen.getByRole("link", { name: "Aide" })).toHaveAttribute("href", HELP);
    expect(screen.queryByText("support-staging@ekylibre.com")).not.toBeInTheDocument();
  });

  it("adresse d'un lien mailto", () => {
    expect(mailtoAddress("mailto:a@b.fr?subject=x")).toBe("a@b.fr");
    expect(mailtoAddress("https://support.ekylibre.com/")).toBeNull();
  });
});

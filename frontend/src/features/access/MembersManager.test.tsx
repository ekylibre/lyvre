import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import { MembersManager } from "./MembersManager";

const LIST = { items: [], meta: { roles: [{ value: "admin", label: "Administrateur" }, { value: "accountant", label: "Expert-comptable" }] } };

afterEach(() => vi.restoreAllMocks());

function mockApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (_url, init) => new Response(
    JSON.stringify(init?.method === "POST" ? { items: [], notices: [] } : LIST),
    { status: init?.method === "POST" ? 201 : 200, headers: { "Content-Type": "application/json" } }));
}

function renderAccess(ekylibre_accounts?: boolean) {
  renderWithProviders(
    <MembersManager id="t" endpoint="/api/v1/access/members" queryKey={["access-members"]}
      actions={(open) => <button type="button" onClick={open}>Donner un accès</button>} />,
    { session: { ...TEST_SESSION, ekylibre_accounts } });
}

describe("MembersManager : donner un accès", () => {
  it("hors plateforme : mot de passe initial proposé", async () => {
    mockApi();
    renderAccess(false);
    await userEvent.click(screen.getByRole("button", { name: "Donner un accès" }));
    expect(await screen.findByLabelText(/Mot de passe initial/)).toBeInTheDocument();
    expect(screen.queryByText(/compte Ekylibre/)).not.toBeInTheDocument();
  });

  it("plateforme : pas de mot de passe, explication du compte Ekylibre, envoi sans mot de passe", async () => {
    const fetchMock = mockApi();
    renderAccess(true);
    await userEvent.click(screen.getByRole("button", { name: "Donner un accès" }));
    const note = await screen.findByRole("note");
    expect(note).toHaveTextContent("compte Ekylibre");
    expect(note).toHaveTextContent("même adresse e-mail");
    expect(note).toHaveTextContent("accès donné par Ekylibre lors de l'abonnement");
    expect(screen.queryByLabelText(/Mot de passe/)).not.toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: /Email/ }), "paul@asso.fr");
    await userEvent.click(screen.getByRole("button", { name: "Donner l'accès" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true));
    const [, init] = fetchMock.mock.calls.find(([, i]) => i?.method === "POST")!;
    const body = JSON.parse(String(init?.body));
    expect(body).toMatchObject({ email: "paul@asso.fr", role: "accountant" });
    expect(body).not.toHaveProperty("password");
  });
});

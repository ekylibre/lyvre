import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import LoginPage, { ALTCHA_REFUSED } from "./LoginPage";

/**
 * ALTCHA sur la connexion de la démonstration : la preuve calculée par le widget part dans le champ
 * `altcha` ; un refus de l'API (403 demo_altcha) relance un défi. Le vrai widget (Web Workers,
 * WebCrypto) ne tourne pas sous jsdom : un élément factice annonce « verified » avec une preuve connue.
 */
let proofs = 0;
vi.mock("altcha", () => {
  class FakeAltcha extends HTMLElement {
    connectedCallback() {
      this.verify();
    }
    verify() {
      const payload = `preuve-${++proofs}`;
      setTimeout(() => this.dispatchEvent(new CustomEvent("statechange", { detail: { state: "verified", payload } })), 10);
    }
    reset() {
      this.dispatchEvent(new CustomEvent("statechange", { detail: { state: "unverified" } }));
    }
  }
  if (!customElements.get("altcha-widget")) customElements.define("altcha-widget", FakeAltcha);
  return {};
});
vi.mock("altcha/i18n/fr-fr", () => ({}));

const ANONYMOUS = { ...TEST_SESSION, user: null, instance: null, instances: [] };

function demoMeta(altcha: boolean) {
  const meta = document.createElement("meta");
  meta.name = "lyvre-demo";
  meta.dataset.email = "demo@ekylibre.org";
  meta.dataset.password = "demo-gaec-joulin";
  meta.dataset.altcha = altcha ? "1" : "";
  document.head.append(meta);
}

/** Réponses successives de POST /api/v1/session/login ; corps envoyés relevés dans `sent`. */
function loginResponses(...responses: Response[]) {
  const sent: Record<string, unknown>[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.includes("/api/v1/session/login")) {
      sent.push(JSON.parse(String(init?.body)));
      return responses.shift() ?? new Response("{}", { status: 500 });
    }
    return new Response("{}", { status: 404 });
  });
  return sent;
}

const refused = () => new Response(JSON.stringify(
  { error: { code: "demo_altcha", message: ALTCHA_REFUSED, reason: "invalid" } }), { status: 403 });

afterEach(() => {
  vi.restoreAllMocks();
  document.querySelector('meta[name="lyvre-demo"]')?.remove();
});

describe("connexion de la démonstration avec ALTCHA", () => {
  it("la preuve du widget part dans le champ altcha", async () => {
    demoMeta(true);
    const sent = loginResponses(new Response(JSON.stringify(ANONYMOUS), { status: 200 }));
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    await waitFor(() => expect(document.querySelector("altcha-widget")).not.toBeNull());
    await userEvent.click(screen.getByRole("button", { name: "Remplir les identifiants" }));
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toMatchObject({ email: "demo@ekylibre.org", altcha: expect.stringMatching(/^preuve-\d+$/) });
  });

  it("refus anti-robot : message, nouveau défi, la seconde tentative part avec une autre preuve", async () => {
    demoMeta(true);
    const sent = loginResponses(refused(), refused());
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    await waitFor(() => expect(document.querySelector("altcha-widget")).not.toBeNull());
    await userEvent.click(screen.getByRole("button", { name: "Remplir les identifiants" }));
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    expect(await screen.findByText(ALTCHA_REFUSED)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[1].altcha).toMatch(/^preuve-\d+$/);
    expect(sent[1].altcha).not.toBe(sent[0].altcha);
  });

  it("démonstration sans ALTCHA : pas de widget, connexion sans preuve", async () => {
    demoMeta(false);
    const sent = loginResponses(new Response(JSON.stringify(ANONYMOUS), { status: 200 }));
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    await userEvent.click(screen.getByRole("button", { name: "Remplir les identifiants" }));
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0].altcha).toBeUndefined();
    expect(document.querySelector("altcha-widget")).toBeNull();
  });
});

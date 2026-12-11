import { afterEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import LoginPage, { afterLogin } from "./LoginPage";

const ANONYMOUS = { ...TEST_SESSION, user: null, instance: null, instances: [] };

afterEach(() => {
  vi.restoreAllMocks();
  document.querySelector('meta[name="lyvre-demo"]')?.remove();
  document.querySelector('meta[name="lyvre-environment"]')?.remove();
  document.querySelector('meta[name="lyvre-sso"]')?.remove();
});

function ssoMeta(passwordAdminOnly: boolean) {
  const meta = document.createElement("meta");
  meta.name = "lyvre-sso";
  meta.dataset.loginUrl = "/auth/oidc/login";
  meta.dataset.passwordAdminOnly = passwordAdminOnly ? "1" : "";
  document.head.append(meta);
}

describe("LoginPage", () => {
  it("affiche l'erreur de connexion une seule fois", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(
      { error: { code: "validation_error", message: "Email ou mot de passe incorrect." } }), { status: 422 }));
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    await userEvent.type(screen.getByLabelText(/Email/), "a@b.c");
    await userEvent.type(screen.getByLabelText(/Mot de passe/), "x");
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Email ou mot de passe incorrect.");
  });

  it("envoie vers le choix d'instance s'il n'y en a pas", () => {
    expect(afterLogin(TEST_SESSION, "/entries/")).toBe("/entries/");
    expect(afterLogin(ANONYMOUS, "/entries/")).toBe("/select-instance?next=%2Fentries%2F");
  });

  it("impose le choix du mot de passe avant tout", () => {
    const flagged = { ...TEST_SESSION, user: { ...TEST_SESSION.user!, must_change_password: true } };
    expect(afterLogin(flagged, "/entries/")).toBe("/password?next=%2Fentries%2F");
  });

  it("démonstration : affiche les identifiants et les remplit", async () => {
    const meta = document.createElement("meta");
    meta.name = "lyvre-demo";
    meta.dataset.email = "demo@lyvre.org";
    meta.dataset.password = "demo-lyvre";
    document.head.append(meta);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    expect(screen.getByText("demo-lyvre")).toBeInTheDocument();
    expect(screen.queryByText("Mot de passe oublié ?")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remplir les identifiants" }));
    expect(screen.getByLabelText(/Email/)).toHaveValue("demo@lyvre.org");
  });

  it("recette : annonce l'environnement de test", () => {
    const meta = document.createElement("meta");
    meta.name = "lyvre-environment";
    meta.content = "staging";
    document.head.append(meta);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    expect(screen.getByRole("note")).toHaveTextContent("Environnement de test d'Ekylibre");
  });

  it("recette : lien vers le support de la recette quand il est configuré", () => {
    const meta = document.createElement("meta");
    meta.name = "lyvre-environment";
    meta.content = "staging";
    meta.dataset.helpUrl = "mailto:support-staging@ekylibre.com";
    document.head.append(meta);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    expect(screen.getByRole("link", { name: "Écrire au support de la recette" }))
      .toHaveAttribute("href", "mailto:support-staging@ekylibre.com");
  });

  it("production : lien vers le support, sans mention de la recette", () => {
    const meta = document.createElement("meta");
    meta.name = "lyvre-environment";
    meta.content = "production";
    meta.dataset.helpUrl = "mailto:support@ekylibre.com";
    document.head.append(meta);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    expect(screen.getByRole("link", { name: "Écrire au support" })).toHaveAttribute("href", "mailto:support@ekylibre.com");
    expect(screen.queryByText(/recette|Environnement de test/i)).not.toBeInTheDocument();
  });

  it("hors recette : pas d'annonce", () => {
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login" });
    expect(screen.queryByText(/Environnement de test/)).not.toBeInTheDocument();
  });

  it("plateforme : connexion par le compte Ekylibre, mot de passe réservé à l'administration", async () => {
    ssoMeta(true);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login?next=%2Fentries" });
    expect(screen.getByRole("link", { name: "Se connecter avec mon compte Ekylibre" }))
      .toHaveAttribute("href", "/auth/oidc/login?next=%2Fentries");
    expect(screen.queryByLabelText(/^Mot de passe/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Administration de Lyvre/ }));
    expect(screen.getByLabelText(/^Mot de passe/)).toBeInTheDocument();
  });

  it("plateforme : affiche le refus de la connexion par le compte Ekylibre", () => {
    ssoMeta(false);
    renderWithProviders(<LoginPage />, { session: ANONYMOUS, route: "/login?sso_error=Pas%20d'acc%C3%A8s" });
    expect(screen.getByRole("alert")).toHaveTextContent("Pas d'accès");
    expect(screen.getByLabelText(/^Mot de passe/)).toBeInTheDocument();
  });
});

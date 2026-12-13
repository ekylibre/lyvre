// Lot MN1 : menu réduit (essentiel, favoris, « Toutes les fonctions ») et page « Toutes les fonctions ».
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import { AppLayout } from "../../app/AppShell/AppLayout";
import FunctionsPage from "./FunctionsPage";

const NAV = [
  { key: "dashboard", label: "Tableau de bord", url: "/" },
  { key: "compta", label: "Compta", items: [
    { key: "entries", label: "Écritures", url: "/entries/" },
    { key: "fixed_and_stock", label: "Immobilisations, emprunts et stocks", items: [
      { key: "assets", label: "Immobilisations", url: "/assets/" },
      { key: "loans", label: "Emprunts", url: "/loans/" },
    ] },
    { divider: true as const },
    { key: "journals", label: "Journaux", url: "/journals/" },
  ] },
  { key: "banque", label: "Banque", items: [
    { key: "bank_accounts", label: "Comptes et caisses", url: "/bank-accounts/" },
    { key: "reconciliation", label: "Rapprochement", url: "/reconciliation/" },
  ] },
  { key: "documents", label: "Documents", url: "/documents/" },
];

const SESSION = { ...TEST_SESSION, nav: NAV, nav_essential: ["dashboard", "entries", "banque"], nav_favorites: ["loans"] };

afterEach(() => vi.restoreAllMocks());

describe("menu réduit", () => {
  it("affiche l'essentiel, les favoris puis « Toutes les fonctions »", () => {
    renderWithProviders(<AppLayout><p /></AppLayout>, { session: SESSION, route: "/" });
    const nav = screen.getByRole("navigation");
    expect(within(nav).getByRole("link", { name: "Écritures" })).toHaveAttribute("href", "/entries/");
    expect(within(nav).getByText("Banque")).toBeInTheDocument();
    expect(within(nav).getByText("Favoris")).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Emprunts" })).toHaveAttribute("href", "/loans/");
    expect(within(nav).queryByRole("link", { name: "Documents" })).toBeNull();   // hors menu réduit
    expect(within(nav).queryByText("Compta")).toBeNull();
    expect(within(nav).getByRole("link", { name: "Toutes les fonctions" })).toHaveAttribute("href", "/fonctions");
  });

  it("marque « Toutes les fonctions » sur une page hors du menu (FR-12)", () => {
    renderWithProviders(<AppLayout><p /></AppLayout>, { session: SESSION, route: "/journals/" });
    expect(screen.getByRole("link", { name: "Toutes les fonctions" })).toHaveAttribute("data-active", "true");
  });

  it("garde l'entrée active quand la page est dans le menu", () => {
    renderWithProviders(<AppLayout><p /></AppLayout>, { session: SESSION, route: "/loans/" });
    expect(screen.getByRole("link", { name: "Emprunts" })).toHaveAttribute("data-active", "true");
    expect(screen.getByRole("link", { name: "Toutes les fonctions" })).not.toHaveAttribute("data-active");
  });

  it("sans menu essentiel (livreur), l'arbre complet sans « Toutes les fonctions »", () => {
    renderWithProviders(<AppLayout><p /></AppLayout>, { session: { ...SESSION, nav_essential: null } });
    expect(screen.getByText("Compta")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Toutes les fonctions" })).toBeNull();
  });
});

describe("page « Toutes les fonctions »", () => {
  it("montre tout l'arbre et filtre sans tenir compte des accents", async () => {
    renderWithProviders(<FunctionsPage />, { session: SESSION, route: "/fonctions" });
    expect(screen.getByRole("link", { name: "Journaux" })).toBeInTheDocument();
    expect(screen.getByText("Immobilisations, emprunts et stocks")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Rechercher une fonction" }), "ecritures");
    expect(screen.getByRole("link", { name: "Écritures" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Journaux" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Banque" })).toBeNull();
  });

  it("épingle une entrée et l'enregistre", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ nav_favorites: ["loans", "journals"] }), { status: 200, headers: { "Content-Type": "application/json" } }));
    renderWithProviders(<FunctionsPage />, { session: SESSION, route: "/fonctions" });
    expect(screen.getByRole("button", { name: "Retirer « Emprunts » des favoris" })).toHaveAttribute("aria-pressed", "true");
    const pin = screen.getByRole("button", { name: "Épingler « Journaux » dans le menu" });
    await userEvent.click(pin);
    const put = fetchMock.mock.calls.find(([url]) => String(url) === "/api/v1/me/nav-favorites");
    expect(put?.[1]?.method).toBe("PUT");
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ nav_favorites: ["loans", "journals"] });
    expect(await screen.findByRole("button", { name: "Retirer « Journaux » des favoris" })).toBeInTheDocument();
  });

  it("sans menu essentiel, pas d'épingle", () => {
    renderWithProviders(<FunctionsPage />, { session: { ...SESSION, nav_essential: null } });
    expect(screen.queryByRole("button", { name: /Épingler/ })).toBeNull();
  });
});

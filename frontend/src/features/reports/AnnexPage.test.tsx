// Lot F (F6.10) : annexe pré-rédigée à la demande, modifiée, validée, rouverte.
import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, TEST_SESSION } from "../../test/render";
import AnnexPage, { type AnnexItem } from "./AnnexPage";

const meta = { fiscal_years: [{ value: "3", label: "2025" }], fiscal_year: { id: 3, label: "2025", start_date: "2025-01-01", end_date: "2025-12-31" }, previous: null };
const empty = { origin: null, drafted_at: null, updated_at: null, updated_by: null, body_html: "" };
const base: AnnexItem = {
  status: "draft", validated_at: null, validated_by: null, archived: false, assistant: true,
  plaquette_url: "/reports/plaquette?fy_id=3",
  sections: [
    { ...empty, key: "faits_marquants", title: "Faits marquants de l'exercice", origin: "assistant",
      body_html: "<p>Achat d'un tracteur.</p>", drafted_at: "2026-12-04T10:00", updated_at: "2026-12-04T10:00" },
    { ...empty, key: "methodes", title: "Règles et méthodes comptables", origin: "assistant_edited",
      body_html: "<p>Méthodes.</p>", drafted_at: "2026-12-04T10:00", updated_at: "2026-12-04T11:00", updated_by: "Paul" },
    { ...empty, key: "posterieurs", title: "Événements postérieurs à la clôture" },
    { ...empty, key: "commentaire", title: "Commentaire de gestion" },
  ],
};

function mockFetch(item: AnnexItem) {
  const calls: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url: String(url), method: init?.method ?? "GET", body: init?.body as string | undefined });
    const body = String(url).startsWith("/api/v1/me/preferences") ? { preferences: {} }
      : init?.method && init.method !== "GET" ? { item, notices: [] } : { item, meta };
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("AnnexPage", () => {
  it("n'appelle pas l'assistant à l'ouverture et montre l'origine de chaque section", async () => {
    const calls = mockFetch(base);
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    expect(await screen.findByText("Brouillon")).toBeInTheDocument();
    expect(screen.getByText(/Pré-rédigée par l'assistant le .* à relire/)).toBeInTheDocument();
    expect(screen.getByText(/modifiée par Paul/)).toBeInTheDocument();
    expect(screen.getAllByText("Vide")).toHaveLength(2);
    expect(calls.filter((c) => c.method !== "GET")).toEqual([]);
  });

  it("pré-rédiger toute l'annexe demande confirmation quand du texte existe", async () => {
    const calls = mockFetch(base);
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    await userEvent.click(await screen.findByRole("button", { name: "Pré-rédiger avec l'assistant" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Remplacer les textes" }));
    const post = calls.find((c) => c.url.endsWith("/annexe/draft"));
    expect(JSON.parse(post?.body ?? "{}")).toEqual({ fy_id: 3 });
  });

  it("une section vide se pré-rédige sans confirmation", async () => {
    const calls = mockFetch(base);
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    const buttons = await screen.findAllByRole("button", { name: "Pré-rédiger cette section" });
    await userEvent.click(buttons[2]);
    const post = calls.find((c) => c.url.endsWith("/annexe/draft"));
    expect(JSON.parse(post?.body ?? "{}")).toEqual({ fy_id: 3, keys: ["posterieurs"] });
  });

  it("sans assistant : saisie à la main, pas de bouton de pré-rédaction", async () => {
    mockFetch({ ...base, assistant: false });
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    expect(await screen.findByText(/L'assistant n'est pas configuré/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Pré-rédiger/ })).toBeNull();
  });

  it("validée : texte figé, rouverture possible tant que la plaquette n'est pas archivée", async () => {
    const validated = { ...base, status: "validated" as const, validated_at: "2026-12-04T12:00", validated_by: "Paul" };
    const calls = mockFetch(validated);
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    expect(await screen.findByText("Validée")).toBeInTheDocument();
    expect(screen.getByText("Achat d'un tracteur.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Valider l'annexe" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Rouvrir l'annexe" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Rouvrir" }));
    expect(calls.some((c) => c.url.endsWith("/annexe/reopen"))).toBe(true);
  });

  it("plaquette archivée ou lecture seule : pas de rouverture", async () => {
    mockFetch({ ...base, status: "validated", validated_at: "2026-12-04T12:00", archived: true });
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe" });
    expect(await screen.findByText(/plaquette archivée, annexe définitive/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Rouvrir l'annexe" })).toBeNull();
  });

  it("expert-comptable : lecture seule", async () => {
    mockFetch(base);
    renderWithProviders(<AnnexPage />, { route: "/reports/annexe",
      session: { ...TEST_SESSION, permissions: { write: false, instance_admin: false } } });
    expect(await screen.findByText("Brouillon")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Valider l'annexe" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Enregistrer" })).toBeNull();
  });
});

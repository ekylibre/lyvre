import { afterEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/render";
import PlaquettePage from "./PlaquettePage";

const meta = { fiscal_years: [{ value: "3", label: "2025" }], fiscal_year: { id: 3, label: "2025", start_date: "2025-01-01", end_date: "2025-12-31" }, previous: null };
const base = {
  final: true, archived: false, mention: "À archiver", sha256: null, archived_at: null, options: [],
  statements: ["Compte de résultat", "Bilan"], optional: [{ value: "balance", label: "Balance" }, { value: "journaux", label: "Journaux" }],
  pdf_url: "/api/v1/reports/plaquette.pdf?fy_id=3", can_archive: true, annex_status: "draft",
  annex_url: "/reports/annexe?fy_id=3",
};

function mockFetch(item: object) {
  const calls: { url: string; body?: string }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body as string | undefined });
    const body = init?.method === "POST" ? { item: { sha256: "ab" }, notices: [] } : { item, meta };
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("PlaquettePage", () => {
  it("liste le contenu et ajoute les pages optionnelles au lien", async () => {
    mockFetch(base);
    renderWithProviders(<PlaquettePage />, { route: "/reports/plaquette" });
    expect(await screen.findByText("À archiver")).toBeInTheDocument();
    expect(screen.getByText("Bilan")).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Balance"));
    expect(screen.getByRole("link", { name: /Télécharger la plaquette/ })).toHaveAttribute(
      "href", "/api/v1/reports/plaquette.pdf?fy_id=3&options=balance");
  });

  it("annexe validée : archivage direct, sans case à cocher", async () => {
    const calls = mockFetch({ ...base, annex_status: "validated" });
    renderWithProviders(<PlaquettePage />, { route: "/reports/plaquette" });
    const button = await screen.findByRole("button", { name: "Archiver" });
    expect(screen.queryByLabelText(/Archiver sans annexe/)).toBeNull();
    await userEvent.click(button);
    const post = calls.find((c) => c.url.endsWith("/plaquette/archive"));
    expect(JSON.parse(post?.body ?? "{}")).toEqual({ fy_id: 3, options: "", without_annex: false });
  });

  it("n'archive qu'une fois « sans annexe » coché", async () => {
    const calls = mockFetch(base);
    renderWithProviders(<PlaquettePage />, { route: "/reports/plaquette" });
    const button = await screen.findByRole("button", { name: "Archiver" });
    expect(button).toBeDisabled();
    await userEvent.click(screen.getByLabelText(/Archiver sans annexe/));
    await userEvent.click(button);
    const post = calls.find((c) => c.url.endsWith("/plaquette/archive"));
    expect(JSON.parse(post?.body ?? "{}")).toEqual({ fy_id: 3, options: "", without_annex: true });
  });

  it("archivée : badge, empreinte, pas de bouton", async () => {
    mockFetch({ ...base, archived: true, mention: null, sha256: "0123456789abcdef0123", archived_at: "2026-12-04T18:00",
      options: ["journaux"], can_archive: false });
    renderWithProviders(<PlaquettePage />, { route: "/reports/plaquette" });
    expect(await screen.findByText("Archivée")).toBeInTheDocument();
    expect(screen.getByText(/Pages optionnelles archivées : Journaux/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Archiver" })).toBeNull();
  });
});

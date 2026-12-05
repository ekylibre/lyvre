// Relevés de compte (lot RQ1) : mois manquants, lien vers le PDF, récupération Qonto au clic.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { notifications } from "@mantine/notifications";
import { renderWithProviders } from "../../test/render";
import { guessMonth, StatementsCard, type StatementsList } from "./StatementsCard";

const uploads = vi.hoisted(() => [] as { url: string; period: FormDataEntryValue | null; file: FormDataEntryValue | null }[]);
vi.mock("../../api/upload", () => ({
  upload: (url: string, form: FormData) => {
    uploads.push({ url, period: form.get("period"), file: form.get("file") });
    return Promise.resolve({ notices: [] });
  },
}));

const LIST: StatementsList = {
  fiscal_year: { id: 1, label: "2026-2027" },
  qonto: { enabled: true, available: true, message: null }, upload: null, removed: [],
  items: [
    { period: "2026-08", statement: null },
    { period: "2026-07", statement: { id: 4, source: "qonto", file_name: "2026-07-statement.pdf", file_size: 41542,
      fetched_at: "2026-11-01T09:00:00", replaced_at: null, url: "/bank-statements/4.pdf" } },
  ],
};

let posts: string[];
let list: StatementsList;
beforeEach(() => {
  posts = [];
  list = LIST;
  uploads.length = 0;
  vi.spyOn(notifications, "show").mockReturnValue("id");
  vi.spyOn(globalThis, "fetch").mockImplementation(((input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input);
    if (init.method === "POST") {
      posts.push(url);
      return Promise.resolve(new Response(JSON.stringify({ result: {}, notices: [] }), { status: 200 }));
    }
    return Promise.resolve(new Response(JSON.stringify(list), { status: 200 }));
  }) as typeof fetch);
});
afterEach(() => vi.restoreAllMocks());

describe("carte Relevés", () => {
  it("liste les mois, ouvre le PDF et récupère les relevés Qonto", async () => {
    renderWithProviders(<StatementsCard bankAccountId={1} />);
    const link = await screen.findByRole("link", { name: "2026-07-statement.pdf" });
    expect(link).toHaveAttribute("href", "/bank-statements/4.pdf");
    expect(screen.getByText("Manquant")).toBeInTheDocument();
    expect(screen.getByText(/1 mois sans relevé/)).toBeInTheDocument();
    expect(screen.getByText("41 Ko")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Récupérer les relevés" }));
    await waitFor(() => expect(posts).toEqual(["/api/v1/bank-accounts/1/statements/fetch"]));
  });

  it("dépose plusieurs relevés, le mois lu dans le nom du fichier", async () => {
    list = { ...LIST, qonto: null, upload: { first: "1990-01", last: "2026-11", qonto_from: null },
      items: [{ period: "2026-10", statement: null }] };
    const user = userEvent.setup();
    renderWithProviders(<StatementsCard bankAccountId={2} />);
    await user.click(await screen.findByRole("button", { name: "Déposer des relevés" }));
    expect(screen.queryByRole("button", { name: "Récupérer les relevés" })).not.toBeInTheDocument();
    const dialog = await screen.findByRole("dialog", { name: "Déposer des relevés de compte" });
    expect(within(dialog).getByRole("button", { name: "Déposer (0)" })).toBeDisabled();
    await user.upload(dialog.querySelector('input[type="file"]') as HTMLInputElement, [
      new File(["%PDF-1.4"], "releve-2019-03.pdf", { type: "application/pdf" }),
      new File(["%PDF-1.4"], "scan.pdf", { type: "application/pdf" }),
    ]);
    expect(within(dialog).getByLabelText("Mois de releve-2019-03.pdf")).toHaveValue("2019-03");
    await user.type(within(dialog).getByLabelText("Mois de scan.pdf"), "2024-05");
    await user.click(within(dialog).getByRole("button", { name: "Déposer (2)" }));
    await waitFor(() => expect(uploads.map((u) => [u.period, (u.file as File).name])).toEqual(
      [["2019-03", "releve-2019-03.pdf"], ["2024-05", "scan.pdf"]]));
    expect(uploads[0].url).toBe("/api/v1/bank-accounts/2/statements");
  });

  it("retire un relevé avec un motif", async () => {
    const user = userEvent.setup();
    renderWithProviders(<StatementsCard bankAccountId={1} />);
    await user.click(await screen.findByRole("button", { name: "Retirer le relevé de juillet 2026" }));
    await user.type(await screen.findByLabelText(/Motif du retrait/), "Relevé d'un autre compte");
    await user.click(screen.getByRole("button", { name: "Retirer le relevé" }));
    await waitFor(() => expect(posts).toEqual(["/api/v1/bank-accounts/1/statements/4/remove"]));
  });
});

describe("mois lu dans le nom d'un relevé", () => {
  it.each([
    ["2024-05-releve.pdf", "2024-05"], ["releve_202405.pdf", "2024-05"], ["CA 05-2024.pdf", "2024-05"],
    ["Relevé mai 2024.pdf", "2024-05"], ["releve-fevrier-2023.pdf", "2023-02"], ["Décembre 2022.pdf", "2022-12"],
    ["scan.pdf", null],
  ])("%s → %s", (name, month) => expect(guessMonth(name)).toBe(month));
});

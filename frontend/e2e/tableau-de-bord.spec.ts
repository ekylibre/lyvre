// Tableau de bord paramétrable (claudedocs/besoins_tableau_de_bord_parametrable.md § 6) : premier accès sur un écran de
// portable (récit 1), composer son tableau (récit 2), revenir au défaut (récit 3), réordonner sur mobile sans
// glisser-déposer (récit 8).
import { expect, test, type Page } from "@playwright/test";
import { login } from "./helpers";

const cells = (page: Page) => page.locator(".lv-dashboard-grid .lv-cell").evaluateAll(
  (nodes) => nodes.map((n) => n.getAttribute("data-cell")));

test("premier accès : l'essentiel tient sur un écran de portable", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await login(page, "Exploitation A E2E", "/");
  await expect(page.locator(".lv-dashboard-grid")).toBeVisible();
  const shown = await cells(page);
  expect(shown.slice(0, 2)).toEqual(["todo", "agenda_week"]);
  for (const key of ["todo", "agenda_week", "result"]) {
    const cell = page.locator(`.lv-cell[data-cell="${key}"]`);
    await expect(cell).toBeVisible();
    const box = await cell.boundingBox();
    expect(box && box.y + box.height <= 768, `${key} visible sans défiler`).toBeTruthy();
  }
});

test("composer son tableau, le retrouver, puis revenir au défaut", async ({ page, browser }) => {
  await login(page, "Exploitation A E2E", "/");
  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
  await expect(page.locator(".lv-dashboard-grid")).toBeVisible();
  const initial = await cells(page);
  expect(initial.slice(0, 2)).toEqual(["todo", "agenda_week"]);

  // « Annuler » ne laisse aucune trace.
  await page.getByRole("button", { name: "Modifier" }).click();
  await page.getByRole("button", { name: "Retirer « Échéancier de la semaine »" }).click();
  await page.getByRole("button", { name: "Annuler" }).click();
  expect(await cells(page)).toEqual(initial);

  // Retirer le solde bancaire, agrandir le résultat, ajouter le graphique des ventes et la calculette des acomptes de
  // TVA, enregistrer.
  await page.getByRole("button", { name: "Modifier" }).click();
  await page.getByRole("button", { name: "Retirer « Solde bancaire »" }).click();
  await page.getByRole("radiogroup", { name: "Taille de « Résultat courant »" }).getByText("M").click();
  await page.getByRole("button", { name: "Ajouter une cellule" }).click();
  await page.getByRole("dialog", { name: "Ajouter une cellule" }).getByRole("button", { name: "Ajouter « Ventes mensuelles »" }).click();
  await page.getByRole("button", { name: "Ajouter une cellule" }).click();
  await page.getByRole("dialog", { name: "Ajouter une cellule" })
    .getByRole("button", { name: "Ajouter « Acomptes de TVA du RSA »" }).click();
  await expect(page.getByRole("button", { name: "Retirer « Acomptes de TVA du RSA »" })).toBeVisible();
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("button", { name: "Modifier" })).toBeVisible();
  const saved = await cells(page);
  expect(saved).not.toContain("chart_bank");
  expect(saved.slice(-2)).toEqual(["chart_sales", "calculator"]);
  await expect(page.locator('.lv-cell[data-cell="result"]')).toHaveAttribute("data-size", "medium");

  // Même tableau après rechargement et dans un autre navigateur.
  await page.reload();
  await expect(page.locator(".lv-dashboard-grid")).toBeVisible();
  expect(await cells(page)).toEqual(saved);
  const other = await (await browser.newContext()).newPage();
  await login(other, "Exploitation A E2E", "/");
  await expect(other.locator(".lv-dashboard-grid")).toBeVisible();
  expect(await cells(other)).toEqual(saved);

  // Récit 3 : revenir au tableau par défaut, après confirmation.
  await page.getByRole("button", { name: "Modifier" }).click();
  await page.getByRole("button", { name: "Revenir au tableau par défaut" }).click();
  await page.getByRole("dialog", { name: "Revenir au tableau par défaut ?" })
    .getByRole("button", { name: "Revenir au tableau par défaut" }).click();
  await expect(page.getByRole("button", { name: "Modifier" })).toBeVisible();
  expect(await cells(page)).toEqual(initial);
});

test("mobile : cellules empilées, ordre changé par les flèches", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page, "Exploitation A E2E", "/");
  await expect(page.locator(".lv-dashboard-grid")).toBeVisible();
  const initial = await cells(page);
  const widths = await page.locator(".lv-dashboard-grid .lv-cell").evaluateAll(
    (nodes) => nodes.map((n) => Math.round(n.getBoundingClientRect().width)));
  expect(new Set(widths.filter((w) => w > 0)).size).toBe(1);   // une seule colonne (cellules vides masquées)

  await page.getByRole("button", { name: "Modifier" }).click();
  await page.getByRole("button", { name: "Descendre « À traiter »" }).click();
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("button", { name: "Modifier" })).toBeVisible();
  expect((await cells(page)).slice(0, 2)).toEqual([initial[1], initial[0]]);

  await page.getByRole("button", { name: "Modifier" }).click();
  await page.getByRole("button", { name: "Revenir au tableau par défaut" }).click();
  await page.getByRole("dialog", { name: "Revenir au tableau par défaut ?" })
    .getByRole("button", { name: "Revenir au tableau par défaut" }).click();
  await expect(page.getByRole("button", { name: "Modifier" })).toBeVisible();
});

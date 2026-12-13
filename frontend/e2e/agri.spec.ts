// Comptabilité agricole (lots AG1.a à AG1.f) : exploitations fictives du jeu d'essai (tests/fixtures/agri) —
// bilan agricole et annexe des biens vivants, soldes intermédiaires, profil fiscal ; micro-BA en recettes et dépenses.
import { expect, test } from "@playwright/test";
import { login } from "./helpers";

test("exploitation au réel : bilan agricole, biens vivants, soldes intermédiaires, fiscalité", async ({ page }) => {
  await login(page, "Exploitation A E2E", "/reports/bilan?fy_id=1");
  await expect(page.getByText("Biens vivants et en-cours (cycle long)")).toBeVisible();
  await expect(page.getByText("Annexe : biens vivants et en-cours de production")).toBeVisible();
  await expect(page.getByText("TOTAL GÉNÉRAL DE L'ACTIF")).toBeVisible();

  await page.goto("/reports/sig?fy_id=1");
  await expect(page.getByRole("heading", { name: "Soldes intermédiaires de gestion" })).toBeVisible();
  await expect(page.getByText("Excédent brut d'exploitation")).toBeVisible();
  await expect(page.getByRole("link", { name: "Exporter en XLSX" })).toBeVisible();

  await page.goto("/configuration/organization?tab=tax");
  await expect(page.getByText("Réel simplifié")).toBeVisible();

  await page.goto("/products/");
  await page.getByRole("button", { name: "Ajouter les articles agricoles" }).click();
  await expect(page.getByText(/article\(s\) agricole\(s\) ajouté\(s\)/)).toBeVisible();
  await expect(page.getByText("Engrais et amendement", { exact: true })).toBeVisible();
});

test("exploitation au micro-BA : recettes et dépenses par catégorie agricole", async ({ page }) => {
  await login(page, "Exploitation D E2E", "/simple/");
  await expect(page.getByRole("heading", { name: "Recettes et dépenses" })).toBeVisible();
  await expect(page.getByRole("navigation").getByText("Écritures")).toHaveCount(0);
  await expect(page.getByText("Marché du samedi").first()).toBeVisible();
  await page.goto("/simple/reports?tab=book&year=2025");
  await expect(page.getByRole("tab", { name: "Livre des recettes" })).toBeVisible();
  await expect(page.getByText("Vente de l'ancien motoculteur")).toBeVisible();
  await expect(page.getByText("exclue du micro-BA").first()).toBeVisible();
  await page.getByRole("tab", { name: "Micro-BA" }).click();
  await expect(page.getByText("Bénéfice forfaitaire")).toBeVisible();
});

test("menu réduit d'une exploitation : 8 entrées, « Toutes les fonctions », pages hors menu accessibles", async ({ page }) => {
  // Lot MN1 (design_tableau_de_bord_parametrable.md § 6.2, FR-8 à FR-12).
  await login(page, "Exploitation A E2E", "/");
  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
  const nav = page.getByRole("navigation");
  for (const label of ["Tableau de bord", "Écritures", "Banque", "Ventes", "Achats", "Échéancier", "Éditions comptables",
    "Documents", "Toutes les fonctions"]) {
    await expect(nav.getByText(label, { exact: true }).first()).toBeVisible();
  }
  await expect(nav.getByText("Configuration", { exact: true })).toHaveCount(0);
  await expect(nav.getByText("Immobilisations", { exact: true })).toHaveCount(0);

  // Une adresse hors menu reste accessible (FR-11) et marque « Toutes les fonctions » (FR-12).
  await page.goto("/assets/");
  await expect(page.getByRole("heading", { name: "Immobilisations" }).first()).toBeVisible();
  await expect(nav.getByRole("link", { name: "Toutes les fonctions" })).toHaveAttribute("data-active", "true");

  // Épingler une entrée l'ajoute aux favoris du menu ; la retirer l'enlève.
  await page.goto("/fonctions");
  await page.getByRole("textbox", { name: "Rechercher une fonction" }).fill("immobilisations");
  await page.getByRole("button", { name: "Épingler « Immobilisations » dans le menu" }).click();
  await expect(nav.getByRole("link", { name: "Immobilisations" })).toBeVisible();
  await page.reload();
  await expect(nav.getByRole("link", { name: "Immobilisations" })).toBeVisible();
  await page.getByRole("textbox", { name: "Rechercher une fonction" }).fill("immobilisations");
  await page.getByRole("button", { name: "Retirer « Immobilisations » des favoris" }).click();
  await expect(nav.getByRole("link", { name: "Immobilisations" })).toHaveCount(0);

  // Récit 5 : « fermage » n'est pas dans le menu ; la recherche le trouve, on l'ouvre et on l'épingle.
  await page.getByRole("textbox", { name: "Rechercher une fonction" }).fill("fermage");
  await page.getByRole("link", { name: "Révision d'un fermage ou d'un loyer" }).click();
  await expect(page).toHaveURL(/\/outils\/fermage/);
  await page.goto("/fonctions");
  await page.getByRole("textbox", { name: "Rechercher une fonction" }).fill("fermage");
  await page.getByRole("button", { name: "Épingler « Révision d'un fermage ou d'un loyer » dans le menu" }).click();
  await expect(nav.getByRole("link", { name: "Révision d'un fermage ou d'un loyer" })).toBeVisible();
  await page.getByRole("button", { name: "Retirer « Révision d'un fermage ou d'un loyer » des favoris" }).click();
});

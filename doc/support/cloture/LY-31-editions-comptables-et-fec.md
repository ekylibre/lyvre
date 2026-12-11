---
id: LY-31
titre: Éditions comptables et FEC
produit: lyvre
mots_cles: [éditions, balance, grand livre, journaux, bilan, compte de résultat, SIG, plaquette, annexe, comptes annuels, FEC, fichier des écritures comptables, export, PDF, Excel, tableur, expert-comptable, archive]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/reports/, /reports/fec, /reports/plaquette, /reports/annexe, /fiscal-years/]
---

## Résumé

Toutes les éditions sont dans **Compta › Éditions comptables** : une carte par état (balance, grand livre, journaux, bilan, compte de résultat, plaquette, FEC…). On choisit l'exercice en haut de la page. Chaque état se télécharge en PDF ou en tableur. Pour l'expert-comptable, le plus simple est le FEC ou l'archive ZIP de l'exercice.

## Les éditions

Cartes de **Compta › Éditions comptables** :

- **Balance**, **Grand livre**, **Journaux**, **Balance âgée des tiers** ;
- **Bilan**, **Compte de résultat**, **Soldes intermédiaires de gestion** ;
- **Liste des immobilisations**, **Simulation des amortissements**, **Échéancier des emprunts** ;
- **Détail des stocks** (exploitation agricole en partie double) ;
- **Export FEC** et **Plaquette des comptes annuels**.

Tant que l'exercice est ouvert ou contient des brouillards, les PDF portent la mention **PROVISOIRE**.

## Formats

- Sur l'écran d'un état, le bouton **Exporter** propose : **PDF**, **Excel (XLSX)**, **LibreOffice (ODS)** et **CSV**. Les mêmes liens sont sous chaque carte.
- Le fichier reprend l'exercice et les réglages affichés (tri et sous-totaux de la balance, compte choisi dans le grand livre ; sans compte, le grand livre complet).
- La plaquette ne se télécharge qu'en PDF.

## Le FEC

Carte **Export FEC** :

1. Choisissez l'exercice, puis **Validées et brouillards** ou **Validées seulement**.
2. Lisez les contrôles : nombre d'écritures, totaux, erreurs qui empêchent de produire le fichier, anomalies, avertissements.
3. Cliquez **Télécharger le FEC**.

Le FEC se produit à tout moment, sans rien valider. Si l'exercice est ouvert ou contient des brouillards, le fichier est marqué « provisoire » dans son nom. Après la clôture définitive, c'est le fichier figé à la clôture qui est servi. **Vue tableur** donne les mêmes lignes en XLSX, ODS ou CSV, pour contrôle : ce fichier n'est pas déposable.

## L'archive pour l'expert-comptable

Dans **Compta › Paramètres comptables › Exercices**, colonne **FEC** (après la clôture provisoire), le bouton **Archive pour l'expert-comptable (ZIP)** rassemble le FEC s'il peut être produit, les relevés de compte de l'exercice et les pièces jointes aux écritures. Un fichier `LISEZMOI.txt` indique les mois sans relevé.

## Plaquette et annexe

- **Plaquette des comptes annuels** : un seul PDF avec couverture, sommaire, identification et états de l'exercice. Des **Pages optionnelles** s'ajoutent en cochant : balance, grand livre, journaux, balance âgée.
- **Annexe** : depuis la plaquette, **Rédiger l'annexe**. Quatre sections de texte libre. **Pré-rédiger avec l'assistant** propose un brouillon, à relire ; sans assistant configuré, on écrit à la main. **Valider l'annexe** la fait entrer dans la plaquette.
- Après la clôture définitive, l'administrateur clique **Archiver** : le PDF est figé. L'archivage demande l'annexe validée, sauf si l'on coche « Archiver sans annexe ».

## À savoir

- L'expert-comptable (accès en lecture seule) consulte et télécharge les éditions, le FEC et l'archive.
- Exploitation agricole : sous les cartes Bilan, Compte de résultat et SIG, un lien **Classeur des états agricoles** donne un classeur Excel.
- En comptabilité simplifiée (recettes et dépenses), ce menu n'existe pas : les états sont dans le menu **États**.

## Problèmes fréquents

- **« Le FEC ne peut pas être produit »** : le SIREN manque (un administrateur le saisit dans **Configuration › Structure**) ou une écriture est déséquilibrée.
- **La colonne FEC affiche « après clôture »** : l'exercice est encore ouvert. Utilisez la carte **Export FEC**, qui marche à tout moment.
- **Le bouton Archiver n'apparaît pas** : la plaquette s'archive seulement après la clôture définitive.

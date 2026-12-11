---
id: LY-33
titre: Immobilisations et amortissements
produit: lyvre
mots_cles: [immobilisation, amortissement, dotation, tableau d'amortissement, linéaire, dégressif, matériel, tracteur, bâtiment, composants, cession, vente d'un matériel, mise au rebut, immobilisation en cours, registre]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/assets/]
---

## Résumé

Le registre est dans **Compta › Immobilisations, emprunts et stocks › Immobilisations**. Chaque fiche porte son plan d'amortissement (linéaire, dégressif ou non amortissable) et son tableau d'amortissement. Les dotations se passent à la clôture, dans l'assistant de clôture : on ne les saisit pas à la main.

## Créer une fiche

1. **Nouvelle immobilisation**.
2. Renseignez le **Libellé**, le **Compte** (classe 2), les dates d'**Acquisition** et de **Mise en service**, la **Valeur d'origine** (hors taxes si l'exercice est soumis à la TVA, sinon TTC).
3. Choisissez la **Méthode** (Linéaire, Dégressif, Non amortissable) et la **Durée (mois)**. En dégressif, Lyvre propose le coefficient fiscal selon la durée.
4. Facultatif : un **Projet** ou, pour une exploitation, une **Activité**, qui reçoivent les dotations.
5. **Créer l'immobilisation**.

Plus rapide : depuis une facture d'achat comptabilisée, le bouton **Créer l'immobilisation** sur une ligne au compte 2… ouvre une fiche préremplie. Vérifiez la durée, proposée par défaut.

Pour des travaux pas encore utilisés, cochez **Immobilisation en cours**. Plus tard, **Mettre en service** sur la fiche vire la valeur sur le compte définitif.

## Reprendre un bien déjà amorti

Sur la fiche, **Déjà amorti (reprise)** et **Au** : le cumul déjà amorti à une date. Le plan continue à partir de là.

Après une reprise d'historique, la page liste les **Immobilisations comptabilisées sans fiche** : un compte du grand livre plus élevé que le registre. **Créer la fiche** ouvre une fiche préremplie, dont la date et la durée restent à saisir.

## Découper un bien en composants

Sur la fiche d'un bien (un bâtiment, par exemple), **Ajouter un composant** : chaque composant (terrain, gros œuvre, toiture…) a sa méthode et sa durée.

## Le calcul

- Lyvre compte en année de 360 jours : chaque mois compte 30 jours.
- Le linéaire part de la date de mise en service ; le dégressif part du premier jour du mois d'acquisition.
- Les dotations déjà passées sont figées : modifier la valeur ou la durée ne recalcule que la suite.
- Le **Tableau d'amortissement** de la fiche montre, par exercice, la dotation, le cumul et la valeur nette.

## Passer les dotations

Dans l'assistant de clôture (voir LY-30), étape **Écritures d'inventaire**, bloc **Dotations aux amortissements** : **Passer les dotations**. Une seule écriture, au dernier jour de l'exercice. **Recalculer les dotations** la refait tant que l'exercice est ouvert.

## Vendre ou jeter un bien

Sur la fiche, **Sortir de l'actif…** : **Cession** ou **Mise au rebut**, la date de sortie et, pour une cession, le prix. Lyvre passe la dotation complémentaire jusqu'à la date, puis sort le bien de l'actif.

## Éditions

**Compta › Éditions comptables** : **Liste des immobilisations** et **Simulation des amortissements** (exercice et cinq suivants). Voir LY-31.

## À savoir

- SCI à l'impôt sur le revenu : par défaut, les amortissements ne sont pas comptabilisés (registre et tableaux seulement). À décider avec l'expert-comptable.
- Comptabilité simplifiée (recettes et dépenses) : registre seulement.
- Exploitation agricole : les animaux reproducteurs et plantations immobilisés (biens vivants) ont leurs champs propres sur la fiche (espèce, effectif…). Leurs en-cours et dépréciations se passent à la clôture.
- Le bouton **Simuler un amortissement**, quand il est proposé, ouvre une calculette sans rien enregistrer.
- La durée d'amortissement et la méthode se valident avec l'expert-comptable.

---
id: LY-25
titre: Tenir une comptabilité simplifiée (recettes et dépenses)
produit: lyvre
mots_cles: [comptabilité simplifiée, recettes et dépenses, comptabilité de trésorerie, nouvelle recette, nouvelle dépense, catégorie, catégories, relevé à catégoriser, catégoriser, micro-BA, états, compte de résultat simplifié, verrouiller l'exercice, passer en partie double, comptabilité d'engagement, sans débit ni crédit]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/simple/, /simple/reports, /configuration/categories, /configuration/organization]
structures: [asso, agri]
---

## Résumé

En comptabilité simplifiée, on saisit des **recettes** et des **dépenses**, sans débit ni crédit, dans le menu **Recettes et dépenses**. Chaque opération porte une **catégorie** (cotisations, assurances, ventes…) qui correspond à un compte du plan comptable. Ce mode est proposé aux associations et aux exploitations agricoles au micro-BA. Le passage en partie double se fait sans rien ressaisir.

## Saisir une recette ou une dépense

1. Ouvrez **Recettes et dépenses**.
2. Cliquez sur **Nouvelle recette** ou **Nouvelle dépense**.
3. Renseignez la **Date**, le **Montant**, le **Libellé**, la **Catégorie** et le compte (**Encaissé sur** ou **Payé depuis** : banque ou caisse).
4. Facultatif : **Tiers**, **Projet**.
5. **Enregistrer**.

L'onglet **Opérations** affiche les totaux **Recettes**, **Dépenses** et **Solde**, avec des filtres par exercice, mois, sens et catégorie. **Modifier** sur une ligne rouvre l'opération.

## Catégoriser le relevé bancaire

1. Importez le relevé de banque (**Imports/Exports › Fichier OFX**).
2. Dans **Recettes et dépenses**, onglet **Relevé à catégoriser**, choisissez la catégorie de chaque ligne.

L'opération est créée à la date et au montant du relevé, et rapprochée. Ensuite, sa date, son montant et son compte suivent le relevé : seuls le libellé, la catégorie, le tiers et le projet se modifient.

Les **Règles de catégorisation** (**Tiers › Règles de catégorisation**) peuvent catégoriser seules les lignes qui reviennent souvent.

## Gérer les catégories

L'administrateur gère les catégories dans **Configuration › Catégories** : deux listes, **Recettes** et **Dépenses**.

- **Ajouter** : un **Libellé** et un compte (compte de produit pour une recette, de charge pour une dépense).
- **Modifier** : libellé, compte, ordre (flèches).
- Décochez **Proposée à la saisie** pour masquer une catégorie sans perdre les opérations passées.

Les catégories sont créées automatiquement au premier accès, d'après le plan comptable de la structure : plan associatif pour une association, plan agricole pour une exploitation.

## États et fin d'exercice

- Le menu **États** donne le compte de résultat par catégorie (exercice et exercice précédent) et la situation de trésorerie.
- Pour figer un exercice : **Compta › Paramètres comptables › Exercices**, bouton **Verrouiller** de la colonne **Verrouillage**. Les opérations ne peuvent plus être saisies ni modifiées. Seul l'administrateur de la structure peut **Déverrouiller**.
- En comptabilité simplifiée, il n'y a ni validation des écritures, ni FEC, ni assistant de clôture.

## Passer en partie double

Chaque opération simple est déjà enregistrée comme une écriture en partie double (banque ou caisse contre le compte de la catégorie). Le passage en partie double ne demande donc aucune reprise : écritures, plan comptable, états complets, assistant de clôture et FEC deviennent disponibles.

L'administrateur de la structure fait ce changement lui-même :

1. Ouvrez **Configuration › Structure**, onglet **Identité**.
2. Dans le cadre **Tenue et données**, cliquez sur **Passer en partie double**.
3. Lisez la fenêtre de confirmation, puis confirmez.

Le changement est **irréversible** depuis cet écran. Les menus **Recettes et dépenses**, **États** et **Configuration › Catégories** sont remplacés par ceux de la partie double. Pour une exploitation au micro-BA, le régime ne change pas (bénéfice forfaitaire, exercice civil), et la reprise d'historique (FEC, Ekylibre) devient possible.

Seul un administrateur du logiciel Lyvre peut revenir en comptabilité simplifiée, depuis la fiche de l'instance ; ce retour est refusé dès qu'une écriture ne se lit pas en recettes et dépenses (comptes de tiers, immobilisations, capitaux…).

## À savoir

- En comptabilité simplifiée, les menus de partie double (Écritures, Achats, Ventes, Rapprochement, Plan comptable, Journaux, Catalogue…) sont masqués.
- Une catégorie absente de la liste de saisie : vérifiez qu'elle est bien **Proposée à la saisie** et du bon sens (recette ou dépense).

## Problèmes fréquents

| Situation | Que faire |
|---|---|
| « Aucune catégorie : Configuration › Catégories. » | Demandez à l'administrateur de créer ou réactiver une catégorie. |
| Date ou montant non modifiables | L'opération vient du relevé : ils suivent le relevé. |
| Saisie refusée sur un exercice | L'exercice est verrouillé : l'administrateur peut le déverrouiller. |
| Besoin de factures de vente ou d'achat | Ces menus demandent la partie double : voir « Passer en partie double ». |

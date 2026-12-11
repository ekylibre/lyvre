---
id: LY-30
titre: Clôturer un exercice
produit: lyvre
mots_cles: [clôture, clôturer, fin d'exercice, assistant de clôture, clôture provisoire, clôture définitive, rouvrir, réouverture, à-nouveaux, report à nouveau, affectation du résultat, écritures d'inventaire, anomalies]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/fiscal-years/, /fiscal-years/<id>/closing]
---

## Résumé

La clôture se fait avec l'assistant de clôture : **Compta › Paramètres comptables › Exercices**, bouton **Clôturer…** sur la ligne de l'exercice. L'assistant contrôle les comptes, aide à passer les écritures de fin d'année, clôture l'exercice puis ouvre le suivant avec les à-nouveaux. La clôture provisoire peut être annulée par un administrateur ; la clôture définitive est irréversible.

## Étapes

Les étapes s'affichent à gauche, avec leur état (À faire, Fait, Ignorée). On les traite dans l'ordre que l'on veut. L'assistant reprend là où on l'a laissé.

1. **Contrôles** : la liste des anomalies, avec un lien **Voir** vers l'écran à corriger : transactions bancaires non rapprochées, écritures déséquilibrées ou datées hors de l'exercice, factures d'achat non comptabilisées, comptes d'attente non soldés, banque ou caisse créditrice. Les lignes « Info » (factures non réglées, écritures en brouillard) ne bloquent pas.
2. **Écritures d'inventaire** : charges à payer, produits à recevoir, charges et produits constatés d'avance. L'assistant propose aussi les **dotations aux amortissements** (**Passer les dotations**) et les charges ou produits constatés d'avance calculés d'après les périodes des factures. Ces écritures sont datées du dernier jour de l'exercice.
3. **Fonds dédiés** : associations seulement.
4. **Résultat** : produits, charges et excédent ou déficit.
5. **Contrôle du FEC** : le fichier des écritures est produit « à blanc » et relu.

Chaque étape se termine par **Marquer comme fait**, ou par **Ignorer…** avec un motif d'au moins 5 caractères. Une étape qui a encore des anomalies ne peut pas être marquée comme faite.

## Clôture provisoire, définitive, réouverture

- **Clôture provisoire** : possible quand toutes les étapes sont faites ou ignorées. Les écritures en brouillard sont validées et numérotées, et l'exercice est verrouillé. Le FEC se télécharge ensuite depuis la liste des exercices (colonne **FEC**).
- **Rouvrir…** (administrateur, motif obligatoire) : annule une clôture provisoire pour corriger un oubli. Les écritures validées par la clôture repassent en brouillard ; les à-nouveaux de l'exercice suivant sont supprimés, à regénérer.
- **Clôture définitive** (administrateur) : le FEC est figé. **Opération irréversible.** Ensuite, l'assistant propose de valider l'annexe et d'archiver la plaquette (voir LY-31).

## Après la clôture

- **Ouverture de l'exercice suivant** : l'assistant affiche les à-nouveaux. Un bouton crée l'exercice suivant s'il n'existe pas, puis passe les à-nouveaux (journal AN, premier jour) et extourne les écritures d'inventaire. **Regénérer les à-nouveaux** reste possible tant que le résultat n'est pas affecté.
- **Affectation du résultat** : souvent quelques mois plus tard, après l'assemblée. On saisit la date de la décision, l'organe (assemblée générale, assemblée des associés…) et la répartition sur les comptes de réserves, de report à nouveau ou de comptes courants d'associés. **Annuler l'affectation** reste possible.

## À savoir

- Qui fait quoi : le trésorier mène les étapes et la clôture provisoire ; l'administrateur fait aussi la clôture définitive et la réouverture ; l'expert-comptable consulte l'assistant sans agir.
- Les écritures passées par l'assistant ne se modifient pas depuis l'écran des écritures : on les reprend dans l'assistant.
- Le numéro des étapes change selon la structure : sans l'étape Fonds dédiés, Clôture est l'étape 5.
- En comptabilité simplifiée (recettes et dépenses), il n'y a ni assistant ni FEC : la liste des exercices propose seulement **Verrouiller**.

## Problèmes fréquents

- **Le bouton Clôture provisoire est grisé** : une étape est encore « À faire ». La liste s'affiche dans l'étape Clôture.
- **« Le FEC ne peut pas encore être produit »** : souvent le SIREN manque. Un administrateur le saisit dans **Configuration › Structure**.
- **Impossible de rouvrir** : la clôture est définitive, ou le résultat est déjà affecté (annulez d'abord l'affectation), ou l'exercice suivant est clôturé, ou ses à-nouveaux sont validés.
- **À-nouveaux impossibles** : l'exercice suivant doit commencer le lendemain de la clôture.

---
id: LY-26
titre: Lettrer un compte client, fournisseur ou associé
produit: lyvre
mots_cles: [lettrage, lettrer, délettrer, compte de tiers, compte client, compte fournisseur, 411, 401, 455, facture et règlement, solde non lettré, ce que doit un client, impayé, lettrage partiel, écart de lettrage, propositions, lettrage automatique, lettrable]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/lettering/]
---

## Résumé

Le lettrage relie, sur un compte de tiers (client 411…, fournisseur 401…, associé 455…), les lignes qui se soldent : une facture et son règlement, un avoir, un acompte. Les factures de vente et d'achat de Lyvre se lettrent **seules** à l'encaissement ou au règlement. Le reste se lettre à la main dans l'onglet **Lettrage** de **Compta › Écritures**, à la souris ou au clavier.

## Lettrage automatique

- **Factures de vente** : à chaque encaissement ou avoir, la ligne client de la facture est lettrée avec ses encaissements et avoirs. Le lettrage est complet si la facture est soldée, **partiel** sinon (code en minuscules).
- **Factures d'achat** : même chose avec leurs règlements.
- **Contrepassation** : l'écriture contrepassée est lettrée avec sa contrepassation.
- Défaire un encaissement défait son lettrage. Un lettrage posé à la main est respecté.

## Lettrer à la main

1. Ouvrez **Compta › Écritures**, onglet **Lettrage**.
2. Choisissez le **Compte**. La liste indique le nombre de lignes ouvertes de chaque compte.
3. Restez sur **Non lettrées** (ou **Lettrées**, **Toutes**). Le **Solde non lettré** du compte s'affiche.
4. Sélectionnez les lignes qui vont ensemble : clic sur la case, ou au clavier.
5. En bas, Lyvre affiche le total sélectionné : débit, crédit, solde.
6. Lettrez :
   - solde nul : **Lettrer (Entrée)**, lettrage complet (code A, B… Z, AA…) ;
   - solde non nul : **Lettrer en partiel**. Ajouter plus tard une ligne à un lettrage partiel le complète.

**Effacer** vide la sélection.

### Au clavier

| Touche | Action |
|---|---|
| `↑` `↓` | Ligne précédente / suivante |
| `Espace` | Sélectionner / désélectionner la ligne |
| `Entrée` | Lettrer la sélection |

## Propositions

Au-dessus du tableau, le cadre **Propositions** suggère des paires de montants opposés (même tiers, dates proches), puis des combinaisons de 2 ou 3 lignes. Cliquez sur **Accepter**, ou **Tout accepter**.

## Petit écart

Si le reste ne dépasse pas le seuil (1 € par défaut), le bouton **Lettrer avec écart** apparaît. Lyvre passe une écriture qui solde le reste en charge ou en produit divers, et le lettrage est complet.

Le seuil et les comptes de l'écart se règlent dans **Configuration › Comptes par défaut** (administrateur), à faire valider par votre expert-comptable.

## Délettrer

Sur une ligne lettrée, bouton **Délettrer**. Si le lettrage avait une écriture d'écart, elle est retirée (contrepassée si elle était validée).

## À savoir

- Le lettrage ne modifie pas l'écriture : une ligne validée ou dans une période verrouillée se lettre et se délettre.
- Comptes lettrables par défaut : 40, 41, 42, 43, 441, 45, 467, 468. Un compte se rend lettrable ou non dans **Compta › Paramètres comptables › Plan comptable**, case **Lettrable**.
- À l'ouverture de l'exercice suivant, chaque ligne non lettrée est reprise à part dans les à-nouveaux : une facture de décembre impayée se lettre avec son encaissement de janvier. Ces lignes portent la mention « à-nouveau ».
- La fiche d'un tiers (**Tiers › Entités**) donne un lien direct vers son lettrage.
- Factures payées avant l'arrivée du lettrage : l'administrateur peut utiliser **Lettrer les pièces déjà payées**.
- Le lettrage figure dans le FEC.

## Problèmes fréquents

| Situation | Que faire |
|---|---|
| « Aucun compte de tiers à lettrer. » | Aucun compte lettrable n'a de lignes. Vérifiez la case **Lettrable** dans le plan comptable. |
| Bouton de lettrage grisé | Sélectionnez au moins deux lignes. |
| Pas de bouton **Lettrer avec écart** | L'écart dépasse le seuil : cherchez la ligne manquante, ou lettrez en partiel. |
| Une ligne lettrée n'a pas de case à cocher | Elle est déjà lettrée complètement : délettrez-la d'abord. |
| Une facture payée reste non lettrée | Vérifiez que l'encaissement ou le règlement a bien été passé sur la facture (fiche de la facture). |

---
id: LY-06
titre: Reprendre son historique (FEC, tableur, sauvegarde Ekylibre)
produit: lyvre
mots_cles: [reprise, historique, importer, FEC, fichier des écritures comptables, ancien logiciel, tableur, Excel, CSV, XLSX, Isacompta, soldes d'ouverture, à-nouveaux, sauvegarde Ekylibre, migrer, changer de logiciel]
statut: brouillon
verifie_le: 2026-12-11
---

## Résumé

Pour arriver avec vos comptes passés, ouvrez **Imports/Exports › Reprise d'historique** (FEC d'un autre logiciel, export Isacompta ou tableur CSV/XLSX), ou **Imports/Exports › Sauvegarde Ekylibre** si vous venez d'Ekylibre. Ces deux écrans sont réservés à l'administrateur de la structure et demandent une comptabilité en partie double. Rien n'est importé tant qu'une anomalie subsiste.

## Avant de commencer

- Vous devez être **administrateur** de la structure (voir LY-03).
- La structure doit être tenue en **partie double** : ces menus n'apparaissent pas en comptabilité simplifiée.
- Sur la recette Ekylibre, l'instance ne doit pas contenir le jeu d'exemple : repartez d'abord à vide (voir LY-04).

## Reprendre un FEC

1. Ouvrez **Imports/Exports › Reprise d'historique**, onglet **Fichier FEC**.
2. Déposez le FEC (.txt), une archive zip « FEC + pièces » ou l'export Isacompta (.ISA).
3. Lisez l'analyse : nombre d'écritures, total débit, période, lettrages et anomalies éventuelles.
4. Vérifiez les **comptes** : un compte de même code est repris, sinon il est créé. Vous pouvez choisir une **Correspondance** vers un compte existant, puis **Réanalyser avec ces correspondances**. Les correspondances sont mémorisées pour les imports suivants.
5. Choisissez **Que reprendre ?** :
   - **L'historique complet de l'exercice** : écritures validées, lettrages repris, exercice clôturé provisoirement. Indiquez le début et la fin de l'exercice.
   - **Seulement les soldes, en à-nouveaux du premier exercice Lyvre** : choisissez l'exercice qui reçoit les à-nouveaux.
6. Cliquez sur **Importer**.

Après un historique complet, générez les à-nouveaux de l'exercice suivant avec l'assistant de clôture. L'historique complet est refusé si l'exercice existe déjà avec des écritures.

**Pièces justificatives** : dans l'archive zip, nommez chaque pièce d'après sa référence de pièce (par exemple `F123.pdf`). Les pièces appariées sont jointes aux écritures. Les autres se rattachent ensuite depuis **Écritures › Déposer des pièces**.

## Reprendre des écritures tenues dans un tableur

1. **Imports/Exports › Reprise d'historique**, onglet **Tableur (CSV, XLSX)**.
2. Déposez le fichier : une ligne de fichier par ligne d'écriture.
3. Vérifiez les colonnes reconnues (date, journal, pièce, compte, libellé, débit, crédit…) et corrigez-les au besoin, puis **Appliquer**.
4. Facultatif : **Mémoriser les colonnes sous le nom** de votre choix pour la prochaine fois.
5. Cliquez sur **Importer en brouillard**.

Les écritures arrivent en brouillard dans l'exercice ouvert de leur date.

## Restaurer une sauvegarde Ekylibre

1. Dans Ekylibre, téléchargez une sauvegarde (**Paramétrage › Sauvegardes**).
2. Dans Lyvre, ouvrez **Imports/Exports › Sauvegarde Ekylibre** et déposez l'archive .zip (4 Go au plus, pièces jointes comprises).
3. Choisissez la période : **À partir du premier exercice ouvert dans Ekylibre (recommandé)**, **À partir d'une année choisie** ou **Tout l'historique**. Cochez ou non la reprise des pièces de la période.
4. Cliquez sur **Analyser** et lisez les contrôles.
5. Si aucun contrôle n'est bloquant, cliquez sur **Restaurer dans cette instance**.

L'analyse et la restauration tournent en arrière-plan : vous pouvez quitter l'écran, une notification annonce la fin. C'est tout ou rien : en cas d'échec, l'instance reste vide. Le rapport se lit à l'écran et se télécharge.

Sont repris notamment : exercices et à-nouveaux, écritures, achats et ventes, tiers, banque, emprunts, pièces de la période et, pour une exploitation, activités, surfaces et dernier inventaire.

## Problèmes fréquents

- **« Restauration impossible dans cette instance »** : l'instance contient déjà des écritures, factures ou transactions bancaires, ou elle est en comptabilité simplifiée. La sauvegarde Ekylibre se restaure dans une instance vide, en partie double. L'analyse reste possible.
- **« … anomalie(s) »** sur un FEC : écriture déséquilibrée ou date illisible. Corrigez le fichier, puis déposez-le de nouveau.
- **Le menu n'apparaît pas** : voir « Avant de commencer ».

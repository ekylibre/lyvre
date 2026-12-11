---
id: LY-20
titre: Saisir une écriture, la valider, la corriger après validation
produit: lyvre
mots_cles: [saisir une écriture, écriture comptable, nouvelle écriture, brouillard, valider, validation, numéro définitif, modifier une écriture, supprimer une écriture, corriger, contrepasser, contrepassation, extourne, annuler une écriture, écart, déséquilibrée, verrouiller, période verrouillée, verrouillage, déverrouiller]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/entries/, /entries/new, /fiscal-years/]
---

## Résumé

Une écriture se saisit dans **Compta › Écritures**, bouton **Saisir une écriture**. Elle reste en **brouillard** (modifiable, supprimable) jusqu'à sa validation, qui lui donne son numéro définitif. Une écriture validée ne se modifie plus : on la corrige en la **contrepassant** (extourne), puis on saisit la bonne. Une **période verrouillée** n'accepte plus aucune saisie ni modification.

## Saisir une écriture

1. Ouvrez **Compta › Écritures**, puis **Saisir une écriture**.
2. Choisissez l'**Exercice** (exercices ouverts seulement), le **Journal**, la **Date** et la **Description**.
3. Sur chaque ligne : le **Compte** (tapez le début du numéro ou un mot du libellé), le **Libellé**, puis un montant au **Débit** ou au **Crédit**.
4. L'**Écart** entre débit et crédit s'affiche en bas. **Enregistrer** reste grisé tant que l'écriture n'est pas équilibrée.
5. **Enregistrer** ouvre l'écriture ; **Enregistrer et saisir la suivante** garde l'exercice, le journal et la date.

Raccourcis utiles : `=` dans un montant met le montant qui équilibre ; `Entrée` dans un montant de la dernière ligne ajoute une ligne préremplie avec l'écart ; `Ctrl+Entrée` enregistre et saisit la suivante. La liste complète est sous le formulaire (**Raccourcis clavier**).

## Valider

La validation attribue le numéro définitif, continu par journal et par exercice.

- Une écriture : bouton **Valider** sur sa fiche.
- Plusieurs : cochez-les dans la liste, puis **Valider (n)**.
- Toutes jusqu'à une date : **Valider jusqu'au…** dans la liste des écritures.

Une écriture déséquilibrée ou datée hors de l'exercice n'est pas validée : Lyvre en affiche la liste. Les écritures des factures et avoirs de vente émis sont validées d'office.

## Corriger une écriture

- **En brouillard** : bouton **Modifier** ou **Supprimer** sur la fiche. Une écriture rapprochée d'une transaction bancaire ne se modifie pas : annulez d'abord le rapprochement.
- **Validée** : bouton **Contrepasser** sur la fiche. Indiquez la date et le **Motif** (obligatoire). Lyvre passe une écriture inverse au même journal. Saisissez ensuite l'écriture correcte.

La contrepassation défait aussi un rapprochement bancaire : la transaction redevient à rapprocher.

Une écriture de facture de vente ne se contrepasse pas : on la corrige par un avoir (voir LY-23).

## Verrouiller une période

Dans **Compta › Paramètres comptables › Exercices**, colonne **Verrouillage** : **Verrouiller…** puis choisissez la date **Verrouiller jusqu'au**.

- Lyvre affiche un aperçu : les écritures en brouillard de la période seront validées.
- Une écriture déséquilibrée dans la période empêche le verrouillage : corrigez-la d'abord.
- Ensuite, plus aucune écriture ne se saisit, ne se modifie ni ne se supprime jusqu'à cette date.
- Les pièces reçues après coup (factures, relevés, règlements) sont passées à la première date ouverte.

**Déverrouiller…** est réservé à l'administrateur de la structure et demande un motif. Les écritures validées le restent.

## À savoir

- Chaque écriture a un **Historique** (création, modifications, validation, contrepassation), avec l'auteur.
- Le tableau de bord signale les écritures en brouillard depuis plus de 3 mois.
- L'administrateur peut annuler le **dernier** lot de validation d'un exercice (**Exercices**, colonne **Validation**, bouton **Lots**), avec un motif.
- L'expert-comptable consulte les écritures sans pouvoir les modifier.
- En comptabilité simplifiée, cet écran n'existe pas (voir LY-25).

## Problèmes fréquents

| Message ou situation | Que faire |
|---|---|
| **Enregistrer** reste grisé | L'écriture n'est pas équilibrée, ou une erreur est signalée sous une cellule. |
| « Écriture validée … : elle ne se modifie plus ; contrepassez-la pour la corriger. » | Utilisez **Contrepasser**. |
| « Période verrouillée jusqu'au … » | Demandez à l'administrateur de déverrouiller, ou saisissez à une date ouverte. |
| « Exercice clôturé : l'écriture ne peut plus être modifiée. » | L'exercice est clos : rien ne se modifie. Voyez avec votre expert-comptable. |
| « Écriture d'une pièce émise : elle se corrige depuis la pièce. » | Corrigez la facture d'origine (avoir pour une vente). |
| **Modifier** grisé | L'écriture est rapprochée : annulez le rapprochement d'abord. |

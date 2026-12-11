---
id: LY-34
titre: Suivre ses emprunts
produit: lyvre
mots_cles: [emprunt, prêt, crédit, prêt bancaire, tableau d'amortissement, échéance, échéancier, capital restant dû, intérêts, assurance emprunteur, différé, rapprochement, banque]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/loans/]
---

## Résumé

Le registre des emprunts est dans **Compta › Immobilisations, emprunts et stocks › Emprunts**. Chaque fiche porte son tableau d'amortissement : calculé par Lyvre, ou collé depuis le tableau de la banque, qui fait foi. Sous la liste, Lyvre compare le capital restant dû et les intérêts de l'exercice avec la comptabilité.

## Créer un emprunt

1. **Nouvel emprunt**.
2. Renseignez l'**Objet**, le **Prêteur**, le **Numéro du prêt**, le **Capital emprunté**, le **Taux annuel (%)**, la **Périodicité** et le **Nombre d'échéances** (différé compris).
3. Dates : **Déblocage** et **Première échéance** (par défaut, une période après le déblocage).
4. S'il y a un différé : **Différé (échéances)** et **Type de différé** : partiel (intérêts seuls) ou total (intérêts capitalisés, seule l'assurance est payée).
5. **Remboursement** : échéances constantes, ou amortissement constant du capital.
6. Assurance : un taux annuel sur le capital initial, **ou** un montant par échéance.
7. Comptes : le **Compte d'emprunt** (16…) est obligatoire. Le **Compte d'intérêts** et le **Compte d'assurance** servent au rapprochement.

Lyvre calcule alors le **Tableau d'amortissement** : capital, intérêts, assurance et restant dû de chaque échéance.

## Reprendre le tableau de la banque

Le tableau de la banque fait foi quand il diffère du calcul (arrondis, jours exacts…).

1. Sur la fiche, **Importer le tableau de la banque**.
2. Collez le tableau depuis un tableur ou un PDF, une ligne par échéance : date ; capital ; intérêts ; assurance ; capital restant dû. Tabulations ou points-virgules ; l'assurance et le restant dû sont facultatifs ; les lignes d'en-tête sont ignorées.
3. **Vérifier** : Lyvre signale un capital total différent de la fiche ou des restants dus qui ne se suivent pas.
4. **Remplacer le tableau**.

Un tableau importé n'est plus recalculé quand on modifie la fiche. **Revenir au calcul** rétablit le tableau calculé.

## Rapprochement avec la comptabilité

Sous la liste, le bloc **Rapprochement** de l'exercice compare, compte par compte :

- le **capital restant dû** au dernier jour de l'exercice, selon les tableaux, avec le solde du compte d'emprunt ;
- les **intérêts des échéances de l'exercice** avec le solde du compte d'intérêts.

Un écart sur le capital demande de vérifier les écritures des échéances de l'exercice. Un écart sur les intérêts n'est pas toujours une erreur : le compte d'intérêts peut porter d'autres charges (intérêts d'un découvert, par exemple).

## Éditions

**Compta › Éditions comptables**, carte **Échéancier des emprunts** : capital, intérêts et assurance de l'exercice et des cinq suivants, en PDF ou en tableur. Il entre dans la plaquette des comptes annuels dès qu'un emprunt court sur l'exercice. Voir LY-31.

## À savoir

- La fiche emprunt ne passe pas d'écriture : chaque échéance se comptabilise depuis la banque, en séparant capital, intérêts et assurance d'après le tableau.
- **Nouvel emprunt** est grisé tant que le plan comptable n'a pas de compte d'emprunt (16…).
- Les emprunts repris d'Ekylibre arrivent avec le tableau d'Ekylibre, qui fait foi.
- Le bouton **Simuler un emprunt**, quand il est proposé, ouvre une calculette sans rien enregistrer.

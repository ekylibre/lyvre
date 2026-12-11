---
id: LY-36
titre: Inventaire de clôture d'une exploitation (stocks, cultures en terre, animaux)
produit: lyvre
mots_cles: [inventaire, stock, stocks, inventaire de clôture, variation de stock, avances aux cultures, cultures en terre, végétaux en terre, animaux, cheptel, lots d'animaux, approvisionnements, en-cours, produits, comptage, décote, dépréciation, barème]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/inventory/]
structures: [agri]
---

## Résumé

L'inventaire se saisit dans **Compta › Immobilisations, emprunts et stocks › Inventaire de clôture**. On y porte, pour l'exercice, les stocks comptés à la clôture, groupe par groupe : approvisionnements, animaux, végétaux en terre, en-cours et produits. Lyvre en tire l'écriture de stock, passée au dernier jour de l'exercice.

## Saisir l'inventaire

1. Choisissez l'exercice en haut de la page.
2. Pour partir d'une base : **Reprendre l'exercice précédent**, ou **Partir des stocks initiaux** s'il n'y a pas d'exercice précédent dans Lyvre. **Importer** accepte aussi un fichier CSV ou Excel.
3. Choisissez le groupe : **Approvisionnements**, **Animaux**, **Végétaux en terre**, **En-cours et produits**.
4. **Ajouter une ligne** : compte de stock, libellé, quantité, unité, méthode de valorisation, valeur.
5. Joignez les **Feuilles de comptage** (PDF ou image) avec **Joindre**.

## Méthodes de valorisation

Selon la catégorie de la ligne, Lyvre propose : **Coût réel**, **Coût standard (barème)**, **Prix de détail moins décote**, **Méthode forfaitaire (réel simplifié)**. Le prix de détail est refusé pour les approvisionnements, les marchandises et les avances aux cultures.

- Les décotes du prix de détail se saisissent par catégorie (**Décotes du prix de détail, par catégorie**).
- Les barèmes de coût standard se gèrent avec le bouton **Barèmes**.
- Une ligne peut porter une **Dépréciation** avec son motif.

Le choix de la méthode se valide avec l'expert-comptable.

## Cultures en terre (avances aux cultures)

Groupe **Végétaux en terre**, bloc **Avances aux cultures** :

1. **Nouvelle culture en terre** : production, surface, date d'implantation, cycle.
2. Ouvrez la fiche et choisissez la méthode : coût standard d'un barème à l'hectare (**Barèmes par ha**), ou coût réel en cochant les charges de l'exercice qui reviennent à cette culture.
3. La fiche alimente sa ligne d'inventaire.

## Animaux

Groupe **Animaux**, bloc **Lots d'animaux** :

1. **Nouveau lot** : espèce, catégorie d'âge, compte, destination.
2. Dans le lot, ajoutez les mouvements en têtes : naissances, achats, ventes, morts, passages vers un autre lot ou vers les immobilisations.
3. Lyvre calcule l'**effectif théorique**. Sur la ligne d'inventaire liée au lot, saisissez l'**Effectif compté (têtes)** ; en cas d'écart, Lyvre demande le motif.

Les mouvements des lots ne passent aucune écriture.

## L'écriture de stock

En bas de la page, le bloc **Écriture de stock** montre le stock initial, le stock final et la variation. **Passer l'écriture** annule le stock initial et constate le stock final au dernier jour de l'exercice, sans extourne à l'ouverture. **Repasser l'écriture** la refait après une correction ; **Annuler** la retire tant qu'elle n'est pas validée. Le même bloc apparaît dans l'assistant de clôture, étape **Écritures d'inventaire** (voir LY-30). Le bouton **XLSX** exporte l'état d'inventaire.

## À savoir

- L'inventaire n'existe qu'en partie double : il n'apparaît pas en comptabilité simplifiée (micro-BA).
- Une fois l'exercice clôturé, l'inventaire est figé.
- Les animaux reproducteurs et plantations immobilisés (biens vivants) relèvent des immobilisations, pas de l'inventaire (voir LY-33).
- Avec l'intégration Ekylibre, **Quantités depuis Ekylibre** reporte les quantités lues dans Ekylibre ; la valeur reste celle de la méthode de la ligne.
- L'édition **Détail des stocks** se trouve dans **Compta › Éditions comptables**.

## Problèmes fréquents

- **« Stocks initiaux sans ligne d'inventaire »** : un stock de l'ouverture n'a pas de ligne cette année. Sans ligne, l'écriture de stock le soldera (stock final nul).
- **Le bouton Passer l'écriture est grisé** : un problème est signalé sous le bloc, ou l'inventaire est vide.
- **« Inventaire saisi, écriture de stock non passée »** (assistant de clôture) : passez l'écriture depuis le bloc **Écriture de stock**.
- **« Écart … avec l'effectif théorique : motif à saisir »** : comparez les mouvements du lot à l'effectif compté, puis notez le motif sur la ligne.

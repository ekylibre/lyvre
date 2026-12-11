---
id: LY-21
titre: Joindre une pièce justificative à une écriture
produit: lyvre
mots_cles: [pièce justificative, justificatif, joindre, pièce jointe, facture scannée, PDF, photo, trombone, déposer des pièces, dépôt groupé, archive zip, référence de pièce, PieceRef, sans pièce, écriture sans justificatif, retirer une pièce, supprimer une pièce, exercice clôturé, écriture validée]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/entries/, /documents/]
---

## Résumé

Sur la fiche d'une écriture, le panneau **Pièces justificatives** permet de **Joindre des pièces** (PDF, JPEG ou PNG, 10 Mo au plus chacune). C'est possible même sur une écriture validée ou dans un exercice clôturé : l'écriture et ses montants ne changent pas. Pour beaucoup de pièces à la fois, **Déposer des pièces** dans **Compta › Écritures** les rattache d'après leur nom de fichier. Une pièce ne se supprime pas : elle se **retire**, avec un motif, et reste conservée.

## Joindre une pièce à une écriture

1. Ouvrez **Compta › Écritures**, puis l'écriture (clic sur sa référence).
2. Dans le panneau **Pièces justificatives**, cliquez sur **Joindre des pièces**.
3. Choisissez un ou plusieurs fichiers.

La pièce s'affiche avec sa taille, sa date de dépôt et son auteur. Le même fichier n'est pas joint deux fois à la même écriture.

Les pièces de l'enregistrement d'origine (facture d'achat, facture de vente, note de frais, décompte de coopérative) s'affichent aussi, en lecture, avec un lien vers cet enregistrement.

## Déposer des pièces en masse

Utile après une reprise d'historique, ou pour joindre les pièces d'un mois entier.

1. Dans **Compta › Écritures**, choisissez l'exercice, puis cliquez sur **Déposer des pièces**.
2. Déposez les fichiers ou une archive zip.
3. Chaque fichier est rattaché à l'écriture dont la **référence de pièce** est son nom, sans l'extension : `F123.pdf` va à l'écriture de référence F123. `F123-2.pdf` aussi, ce qui permet plusieurs fichiers pour une même écriture.
4. Contrôlez le résultat avant de confirmer :
   - **Appariée** : une écriture trouvée, case cochée ;
   - **Ambiguë** : plusieurs écritures possibles, choisissez la bonne ;
   - **Sans écriture** : aucune référence ne correspond, recherchez l'écriture à la main ou laissez le fichier ;
   - **Déjà jointe** : le fichier est déjà sur cette écriture ;
   - **Refusée** : type ou taille non acceptés.
5. Cliquez sur **Rattacher (n)**. Rien n'est rattaché avant ce clic.

## Trouver les écritures sans pièce

Dans **Compta › Écritures**, filtre **Pièces** › **Sans pièce**. La colonne **Pièces** montre le nombre de pièces jointes (trombone).

Le filtre ne retient pas les écritures qui n'appellent pas de justificatif : à-nouveaux, écritures de clôture et d'inventaire, écritures d'écart de lettrage, contrepassations. Une écriture dont la facture d'origine a sa pièce n'y figure pas non plus.

C'est un simple filtre : la clôture ne bloque pas sur les écritures sans pièce.

## Retirer une pièce

1. Sur la fiche de l'écriture, cliquez sur **Retirer** à côté de la pièce.
2. Saisissez le **Motif du retrait** (obligatoire), puis **Retirer la pièce**.

La pièce sort de l'écriture mais reste conservée. L'administrateur de la structure la revoit avec **Afficher les pièces retirées** : qui l'a retirée, quand et pourquoi.

## À savoir

- L'expert-comptable consulte les pièces mais ne peut pas en joindre.
- Toutes les pièces d'écritures se retrouvent aussi dans le menu **Documents**, rubrique « Pièces d'écritures ».
- Joindre une pièce ne modifie ni l'écriture, ni le FEC déjà produit.

## Problèmes fréquents

| Message | Que faire |
|---|---|
| « fichier trop volumineux (maximum 10 Mo) » | Compressez le PDF ou réduisez la photo. |
| « type de fichier non accepté (PDF, JPEG ou PNG) » | Convertissez le fichier (une photo HEIC d'iPhone, par exemple) en JPEG ou PDF. |
| « pièce déjà jointe à cette écriture » | Le même fichier est déjà là : rien à faire. |
| Fichier « Sans écriture » au dépôt groupé | Le nom ne correspond à aucune référence de pièce de l'exercice : vérifiez l'exercice choisi, renommez le fichier, ou choisissez l'écriture à la main. |
| Bouton **Joindre des pièces** absent | Votre accès est en lecture seule (expert-comptable). |

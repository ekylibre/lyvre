---
id: LY-22
titre: Enregistrer une facture d'achat
produit: lyvre
mots_cles: [facture d'achat, facture fournisseur, achat, saisir une facture, déposer une facture, scanner, photo, OCR, Factur-X, facture électronique, fournisseur, compte de charge, produit par défaut, à compléter, à vérifier, doublon, règlement, payer une facture, régler, paiement en plusieurs fois, avoir fournisseur, supprimer une facture]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/purchases/, /purchases/new]
---

## Résumé

Dans **Achats › Factures d'achat**, bouton **Nouvelle facture**, déposez le fichier de la facture (PDF, JPEG ou PNG, 10 Mo au plus). Lyvre le lit et préremplit le formulaire : vérifiez les champs encadrés **à vérifier**, puis **Enregistrer la facture**. Une facture complète est comptabilisée aussitôt. Le règlement est passé automatiquement quand le paiement est trouvé sur le relevé bancaire, ou se choisit sur la fiche de la facture.

## Saisir la facture

1. Ouvrez **Achats › Factures d'achat**, puis **Nouvelle facture**.
2. Déposez le fichier dans la zone, ou cliquez-la pour le choisir.
3. Lyvre lit, dans cet ordre : la facture électronique **Factur-X** jointe au PDF (valeurs exactes), le texte du PDF, ou l'image par reconnaissance de texte (scan, photo : quelques secondes, 3 premières pages).
4. Le formulaire s'ouvre avec la pièce affichée à côté. Contrôlez les champs marqués **à vérifier**.
5. Cliquez sur **Enregistrer la facture**. Rien n'est enregistré avant.

Sans fichier : lien **Saisir sans fichier**.

## Fournisseur

Lyvre reconnaît le fournisseur par son n° de TVA, son SIRET, son IBAN ou son nom. Sinon, choisissez **+ Créer un fournisseur…** (le nom lu est proposé), ou cherchez-le dans Sirene. Les identifiants lus complètent la fiche du fournisseur s'ils y manquent.

## Lignes et compte proposé

Lyvre crée une ligne par taux de TVA, avec le **produit par défaut du fournisseur** (à défaut « Achats divers »), qui préremplit le compte de charge et le taux.

- Changez le produit ou le compte d'une ligne si besoin. Tapez un nom absent du catalogue pour le créer sur place.
- Pour un fournisseur sans produit par défaut, le premier produit précis choisi (autre qu'« Achats divers ») le devient pour les factures suivantes.
- Le total des lignes doit égaler le TTC, sinon la facture reste **à compléter**.
- Une remise obtenue se saisit en ligne négative.
- Le produit par défaut se règle aussi sur la fiche du fournisseur (**Tiers › Entités**).

## Comptabilisation

Une facture complète est passée au journal des achats (AC), à sa date : charge, TVA déductible si l'exercice est soumis à la TVA, et compte du fournisseur (401…). Une facture incomplète reste **à compléter** ; les motifs s'affichent sur sa fiche.

Tant qu'elle n'est pas comptabilisée, **Modifier l'en-tête** corrige le fournisseur, le numéro, les dates, les montants et remplace la pièce.

## Règlement

- **Automatique** : Lyvre cherche sur le relevé bancaire un débit du montant TTC autour de la date de la facture. S'il en trouve un seul, il passe le règlement et le rapproche.
- **Au choix** : sur la fiche de la facture, rubrique **Règlement**, cochez une ou plusieurs transactions, puis **Régler avec cette transaction**. Plusieurs transactions = paiement en plusieurs fois ; la fiche affiche le restant à régler.
- **Depuis le relevé** : dans la liste des transactions du compte (**Banque › Comptes et caisses**), action **Rattacher à une facture**.
- Un règlement se défait depuis la fiche (**Défaire**).

## À savoir

- Cochez **Avoir** pour un avoir fournisseur : l'écriture est inversée.
- **Période du / au** (facultatif) : pour une assurance ou un abonnement annuel ; la clôture propose alors la charge constatée d'avance.
- Le menu **Achats** n'existe pas en comptabilité simplifiée (voir LY-25).
- Avec l'intégration Qonto, les factures reçues dans Qonto arrivent seules.

## Problèmes fréquents

| Situation | Que faire |
|---|---|
| « Doublon possible » | Même fournisseur et même numéro (ou même date et même TTC). Si ce n'est pas un doublon, cochez **Ce n'est pas un doublon : enregistrer quand même**. |
| « Rien n'a pu être lu dans le fichier » | Saisissez les champs à la main. |
| Facture **à compléter** | Lisez les motifs sur la fiche : fournisseur à rattacher, total des lignes ≠ TTC, taux de TVA à confirmer, exercice absent ou clôturé… |
| Suppression refusée | La facture est liée à un paiement (défaites-le d'abord), à un avoir, ou son écriture est dans un exercice clôturé. |

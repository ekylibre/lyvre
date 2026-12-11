---
id: LY-23
titre: Créer un devis, une facture ou un avoir de vente
produit: lyvre
mots_cles: [facture de vente, facturer, facture client, devis, avoir, émettre une facture, numéro de facture, numérotation, brouillon, PDF, Factur-X, envoyer une facture, e-mail, relancer, relance, encaisser, encaissement, paiement client, payée, facture récurrente, abonnement, à émettre, annuler une facture, transformer un devis]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/sales/, /sales/due, /sales/recurring]
---

## Résumé

Devis, factures et avoirs se gèrent dans **Ventes › Factures, avoirs et devis**. On prépare un **brouillon**, puis on l'**Émet** : il reçoit son numéro définitif et son PDF, et une facture passe son écriture comptable. Une facture émise ne se modifie plus : on la corrige par un **avoir**. L'envoi par e-mail se fait avec le bouton **Envoyer**, l'encaissement avec **Encaisser**.

## Créer une facture

1. Ouvrez **Ventes › Factures, avoirs et devis**, puis **Nouvelle facture**.
2. Choisissez le **Client** (ou **+ Nouveau client…** : complétez ensuite son adresse sur sa fiche, elle est obligatoire sur la facture).
3. Renseignez la date, l'échéance (vide : délai de paiement par défaut), la période de prestation si besoin, puis les lignes (produit du catalogue ou ligne libre).
4. **Enregistrer le brouillon**. Le brouillon se modifie, se supprime et a un **Aperçu PDF**.
5. Sur la fiche, **Émettre**. Si quelque chose manque (mentions de la structure, adresse du client, exercice…), la liste s'affiche sous « À compléter avant l'émission » et le bouton reste grisé.

À l'émission : numéro `F-AAAA-NNNN` (continu, par année), écriture au journal des ventes, PDF **Factur-X** conservé.

## Créer un devis

**Nouveau devis**, puis comme une facture, avec une date **Valable jusqu'au** (vide : 30 jours). Émis, il est numéroté `D-AAAA-NNNN` et n'a pas d'écriture.

Ensuite : **Accepté** ou **Refusé** ; il passe « Expiré » après la date de validité. **Transformer en facture** crée un brouillon de facture qui reprend le devis.

## Faire un avoir

Sur une facture émise, bouton **Avoir** : choisissez les **Lignes à créditer** et le **Motif**, puis **Créer le brouillon d'avoir**. Le brouillon se modifie, puis s'émet (`AV-AAAA-NNNN`, écriture inverse). Quand les avoirs atteignent le montant de la facture, elle passe **annulée**.

## Envoyer et relancer

- **Envoyer** (fiche d'une pièce émise) : destinataires, copie, objet et message modifiables, PDF joint. L'envoi demande l'intégration e-mail (SMTP) activée.
- **Relancer** : sur une facture échue non soldée. Le filtre **Échues** de la liste les regroupe.

## Encaisser

Sur la fiche de la facture, **Encaisser** :

- **Transaction bancaire** : cochez un ou plusieurs crédits du relevé ;
- **Chèque, espèces…** : montant, date, compte d'encaissement et mode.

La facture passe **Payée en partie**, puis **Payée**. **Défaire** annule un encaissement. **Rapprocher les encaissements** (liste) encaisse d'un coup les factures dont le restant dû correspond à un seul crédit bancaire.

## Factures récurrentes

**Ventes › Factures récurrentes** › **Nouvelle facture récurrente** : client, lignes, périodicité (mensuelle, trimestrielle, annuelle), jour d'échéance (1 à 28), début, fin, terme à échoir ou échu. `{periode}` dans une désignation devient la période facturée.

Chaque échéance arrivée est préparée en brouillon dans **Ventes › À émettre**, jamais deux fois. Vérifiez, puis **Émettre** ou **Émettre et envoyer** en lot.

## À savoir

- Avant la première facture, l'administrateur renseigne **Configuration › Structure** (identité, mentions légales, onglet Facturation).
- Exercice non soumis à la TVA : la facture porte « TVA non applicable, art. 293 B du CGI ».
- Avec l'intégration Qonto, la case **Émettre avec Qonto** fait numéroter la pièce par Qonto.
- L'expert-comptable consulte les ventes sans les modifier.
- Le menu **Ventes** n'existe pas en comptabilité simplifiée (voir LY-25).

## Problèmes fréquents

| Situation | Que faire |
|---|---|
| **Émettre** grisé | Complétez ce qu'indique « À compléter avant l'émission ». |
| Erreur dans une facture émise | Faites un avoir, puis une nouvelle facture. |
| « L'envoi par email nécessite l'intégration SMTP (emails), désactivée. » | Demandez à l'administrateur de la structure d'activer cette intégration (**Configuration › Intégrations**). |
| « Aucun crédit bancaire disponible autour de la date de la facture » | Importez le relevé, ou choisissez **Chèque, espèces…**. |

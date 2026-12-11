---
id: LY-10
titre: Ajouter un compte bancaire ou une caisse
produit: lyvre
mots_cles: [compte bancaire, ajouter un compte, créer un compte, caisse, espèces, 512, 53, IBAN, solde d'ouverture, solde initial, apport initial, banque]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/bank-accounts/]
---

## Résumé

Un compte bancaire ou une caisse se crée dans **Banque › Comptes et caisses**, bouton **Créer un compte**. Chaque compte bancaire est lié à un compte comptable 51… (en général 512…), chaque caisse à un compte 53…. Pour un compte bancaire, saisissez ensuite son **solde d'ouverture** : sans lui, le solde bancaire affiché est incomplet.

## Étapes

1. Ouvrez **Banque › Comptes et caisses**.
2. Cliquez sur **Créer un compte**.
3. Choisissez la **Nature** : **Compte bancaire** ou **Caisse (espèces)**.
4. Saisissez le **Libellé** (par exemple le nom de la banque et du compte).
5. Pour un compte bancaire, l'**IBAN** est facultatif. Les espaces sont retirés.
6. Choisissez le **Compte comptable** : un compte 51… pour une banque, 53… pour une caisse. Lyvre propose le premier compte 512 (ou 53) du plan.
7. Cliquez sur **Créer le compte**.

Si aucun compte 51… (ou 53…) n'existe dans le plan comptable, un message le signale avec un lien pour en créer un.

## Saisir le solde d'ouverture (compte bancaire)

Dans la liste, la colonne **Solde bancaire** affiche **Solde d'ouverture à saisir** tant qu'il manque.

1. Cliquez sur ce badge (ou, plus tard, sur le montant du solde bancaire pour le modifier).
2. **Date** : Lyvre propose une date (début de synchronisation Qonto, sinon début de l'exercice de la première transaction, sinon début de l'exercice en cours).
3. **Solde d'ouverture** : le solde de votre relevé bancaire **au début de la journée choisie**. Il peut être négatif.
4. Cochez au besoin **Passer l'écriture d'apport initial (banque contre fonds propres)**, puis choisissez le **Compte de contrepartie** :
   - association : 102 (apport définitif) ou 103 (avec droit de reprise) ;
   - société ou SCI : 101 (capital) ou 108 (compte de l'exploitant) ;
   - exploitation agricole : 101, 108 ou 455 (comptes courants d'associés).
   Un compte marqué « à créer » est ajouté au plan à l'enregistrement.
5. Cliquez sur **Enregistrer**.

Le solde bancaire affiché = solde d'ouverture + transactions importées (OFX ou Qonto) depuis cette date.

La colonne **Solde comptable**, à côté, donne le solde des écritures du compte 512…, à-nouveaux de reprise compris, à la même date que le solde bancaire : fin de l'exercice affiché, au plus aujourd'hui (voir LY-16).

## À savoir

- La case d'écriture d'apport n'est proposée que si rien n'est encore passé sur le compte 512 avant cette date (ni écriture, ni à-nouveaux). Sinon, le solde est déjà repris en comptabilité : Lyvre n'enregistre que le solde bancaire, sans écriture.
- L'écriture d'apport est refusée si la date tombe dans un exercice clôturé, une période verrouillée, ou hors de tout exercice.
- **Retirer le solde d'ouverture** (dans la même fenêtre) supprime aussi l'écriture d'apport.
- Une caisse n'a ni IBAN, ni solde bancaire, ni relevé. Ses entrées et sorties se saisissent avec le bouton **Mouvements**, puis **Nouveau mouvement** ou **Dépôt en banque**.
- Conseil : liez chaque compte bancaire à son propre compte 512…. Le rapprochement cherche les écritures sur le compte comptable du compte bancaire : deux banques sur le même 512 mélangeraient leurs écritures.
- Un compte qui a des transactions ou des relevés de compte conservés ne peut pas être supprimé.
- Le profil expert-comptable (lecture seule) ne peut pas créer de compte.

## Voir aussi

- LY-11 Importer un relevé OFX
- LY-12 Connecter Qonto
- LY-16 Écart entre solde bancaire et solde comptable

---
id: LY-12
titre: Connecter Qonto (transactions et factures d'achat)
produit: lyvre
mots_cles: [Qonto, connecter, synchroniser, synchronisation, clé API, identifiant, intégration, néobanque, transactions Qonto, factures Qonto, justificatif, relevés Qonto]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/configuration/integrations/, /bank-accounts/qonto, /bank-accounts/]
---

## Résumé

Avec Qonto, plus besoin de fichier OFX : Lyvre lit vos transactions et vos factures d'achat par l'API de Qonto. Un administrateur active l'intégration dans **Configuration › Intégrations › Qonto**, puis rattache chaque compte Qonto à un compte bancaire de Lyvre. Ensuite, le bouton **Synchroniser Qonto** du compte importe les transactions, sans jamais créer de doublon.

## Étape 1 : activer l'intégration (administrateur)

1. Ouvrez **Configuration › Intégrations**, puis la fiche **Qonto**.
2. Cliquez sur **Activer**.
3. Renseignez l'**Identifiant (login)** et la **Clé secrète**. Vous les trouvez dans Qonto, rubrique **Intégrations et partenariats › Clé API**.
4. Laissez vide le **Jeton bac à sable (optionnel)** : il sert uniquement aux essais.
5. Cliquez sur **Enregistrer et tester**. Le test affiche le nom de l'organisation et son nombre de comptes.

Les réglages valent pour votre structure seulement. Une clé enregistrée n'est jamais réaffichée.

## Étape 2 : choisir le périmètre

Sur la même fiche, rubrique **Périmètre** :

- **Relevés de compte** : synchronisation des transactions ;
- **Achats** : factures fournisseurs ;
- **Ventes** : émission des factures par Qonto.

Par défaut : relevés et achats. Cliquez sur **Enregistrer le périmètre**. Une partie décochée disparaît des écrans.

## Étape 3 : rattacher les comptes (administrateur)

1. Ouvrez **Banque › Comptes et caisses**, bouton **Comptes Qonto**.
2. Pour chaque compte Qonto, choisissez **un compte bancaire existant** (celui de même IBAN est proposé) ou **un nouveau compte bancaire** (libellé et compte comptable 512…).
3. Indiquez la date **Synchroniser à partir du**.
4. Cliquez sur **Rattacher**.

Seuls les comptes rattachés sont synchronisés.

## Étape 4 : synchroniser les transactions

Dans **Banque › Comptes et caisses**, cliquez sur le nom du compte Qonto, puis sur **Synchroniser Qonto**. La synchronisation tourne en arrière-plan. Le résumé indique les transactions nouvelles, mises à jour et annulées.

- La première fois, Lyvre lit toutes les transactions depuis la date de début.
- Ensuite, seulement ce qui a changé dans Qonto. Relancer ne crée jamais de doublon.
- Lyvre reprend de Qonto la note, le justificatif et la catégorie Qonto. Il ne modifie jamais le montant, la date, le rapprochement, le tiers ni la catégorie posée par une règle de Lyvre.

Après la synchronisation, Lyvre règle les factures d'achat payées par ces transactions, applique les règles de catégorisation, encaisse les factures de vente dont le restant dû égale un seul crédit, rattache les tiers de même nom et récupère les relevés de compte PDF.

## Étape 5 : synchroniser les factures d'achat

Dans **Achats › Factures d'achat**, cliquez sur **Synchroniser les factures Qonto**. Les factures arrivent, sont comptabilisées quand elles sont complètes, et réglées par les paiements Qonto.

## Problèmes fréquents

- **Bandeau « contrepartie(s) à valider »** sur le compte : des débits n'ont pas de tiers. Cliquez sur **Valider les contreparties** pour créer le fournisseur, rattacher à un tiers existant ou ignorer.
- **Transaction annulée par Qonto** : elle est marquée « Annulée par la banque » et ne peut plus être rapprochée. Si elle l'était déjà, un bandeau rouge la signale avec l'écriture liée : cette écriture est à revoir (voir LY-13, « Défaire un rapprochement »).
- **Transactions manquantes avant la date de début** : un administrateur recule la date **Synchroniser à partir du** sur la page du compte, puis **Enregistrer la date**. Tout est relu, sans doublon.
- **Ne pas importer d'OFX** sur un compte Qonto : cela créerait des doublons.
- **Détacher de Qonto** (page du compte, administrateur) arrête la synchronisation ; les transactions déjà importées restent.
- **« Ventes » refusée** : si SUPER PDP est active, la partie Ventes de Qonto ne peut pas être cochée (une seule plateforme de facturation électronique à la fois).

## Voir aussi

- LY-10 Ajouter un compte bancaire ou une caisse
- LY-14 Règles de catégorisation
- LY-15 Relevés de compte PDF

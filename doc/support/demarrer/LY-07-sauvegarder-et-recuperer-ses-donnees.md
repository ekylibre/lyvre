---
id: LY-07
titre: Sauvegarder et récupérer ses données
produit: lyvre
mots_cles: [sauvegarde, télécharger une sauvegarde, administrateur de la structure, sauvegarder, backup, exporter, export, récupérer mes données, télécharger, restaurer, zip, pièces jointes, FEC, archive, expert-comptable, quitter Lyvre, portabilité]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/fiscal-years/, /configuration/organization, /instances/]
---

## Résumé

Tout utilisateur peut télécharger, pour un exercice clôturé, le **FEC** et l'**Archive pour l'expert-comptable** (FEC, relevés de compte et pièces jointes aux écritures), depuis **Compta › Paramètres comptables › Exercices**, colonne **FEC**. L'administrateur de la structure télécharge la sauvegarde complète de sa structure (.zip avec la base et les pièces jointes) depuis **Configuration › Structure**. La restauration d'une sauvegarde reste réservée aux administrateurs du logiciel Lyvre (fiche de l'instance). Sur la plateforme Ekylibre, les sauvegardes du serveur sont aussi assurées par la plateforme.

## Télécharger le FEC et l'archive d'un exercice (tous les rôles)

1. Ouvrez **Compta › Paramètres comptables › Exercices**.
2. Sur la ligne de l'exercice, cliquez sur **FEC**. Pour un exercice encore ouvert, la colonne indique « après clôture ».
3. Dans la fenêtre :
   - **Télécharger …** : le fichier des écritures comptables (FEC) ;
   - **Archive pour l'expert-comptable (ZIP)** : le FEC s'il peut être produit, les relevés de compte des mois de l'exercice, les pièces jointes aux écritures, et un fichier `LISEZMOI.txt` qui signale les manques (par exemple les mois sans relevé).

Le FEC est produit après la clôture provisoire. Après la clôture définitive, il est figé.

Si Lyvre affiche « Le FEC ne peut pas encore être produit », suivez l'indication : par exemple **Renseigner le SIREN** dans **Configuration › Structure**.

## Télécharger un document précis

Le menu **Documents** liste les fichiers rangés dans Lyvre. Ouvrez-en un, puis cliquez sur **Télécharger**.

## Télécharger une sauvegarde de sa structure (administrateur de la structure)

1. Ouvrez **Configuration › Structure**, onglet **Identité**.
2. Dans le cadre **Tenue et données**, cliquez sur **Télécharger une sauvegarde**.

Le fichier `<nom-court>-AAAAMMJJ-HHMMSS.zip` contient la base de votre structure et ses pièces jointes, rien d'autre. Il n'est pas conservé sur le serveur : chaque clic produit une nouvelle archive. Elle contient aussi les identifiants des intégrations : gardez-la en lieu sûr et ne l'envoyez pas par un e-mail non chiffré.

Pour restaurer cette archive, adressez-vous à l'administrateur du logiciel (ou au support, voir LY-05) : un administrateur de structure ne peut pas restaurer.

## Sauvegarde complète d'une instance (administrateurs du logiciel)

Réservé aux administrateurs du logiciel Lyvre, par exemple sur une installation autonome.

1. Menu utilisateur › **Instances**, puis cliquez sur l'instance.
2. Dans le cadre **Sauvegardes**, cliquez sur **Créer une sauvegarde**.
3. Cliquez sur **Télécharger** sur la ligne de la sauvegarde.

L'archive .zip contient la base de l'instance et ses pièces jointes. Elle contient aussi les identifiants des intégrations : gardez-la en lieu sûr et ne l'envoyez pas par un e-mail non chiffré.

Les sauvegardes ne sont pas supprimées automatiquement ; **Supprimer** retire une sauvegarde de la liste, définitivement. Pour une conservation longue, téléchargez-les et rangez-les hors de Lyvre.

### Restaurer une sauvegarde

1. Sur la fiche de l'instance, cliquez sur **Restaurer un fichier…**.
2. Déposez l'archive .zip (ou un ancien fichier .db, base seule).
3. Saisissez le nom court (slug) de l'instance pour confirmer, puis **Restaurer**.

Avant de restaurer, Lyvre crée une sauvegarde de sécurité de l'état actuel, de type **Pré-restauration**. Pour revenir en arrière, téléchargez-la puis restaurez-la de la même façon.

## À savoir

- Les sauvegardes complètes ne concernent que les instances sur une base SQLite. Pour une autre base, Lyvre affiche que la sauvegarde n'est pas disponible (« Sauvegarde non disponible sur ce serveur »).
- Le trésorier et l'expert-comptable n'ont pas le bouton **Télécharger une sauvegarde** : demandez l'archive à l'administrateur de la structure.

## Problèmes fréquents

| Message | Que faire |
|---|---|
| « Le fichier n'est ni une base SQLite ni une archive de sauvegarde » | Le fichier ne vient pas d'une sauvegarde Lyvre, ou il est abîmé. |
| « Archive refusée : … » | L'archive a été modifiée ou ne vient pas de Lyvre. Utilisez une archive produite par Lyvre. |
| « Le fichier dépasse la taille maximale » | Le fichier est trop gros pour être déposé : contactez l'administrateur du serveur. |

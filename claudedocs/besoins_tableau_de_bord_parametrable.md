# Spécification des besoins — Tableau de bord paramétrable et menu réduit

> **Statut : BESOINS COMPLETS POUR LA CONCEPTION** (Q-1, Q-3, Q-4 et Q-8 tranchées le 12/12/2026, § 7).
> Sortie de `/sc:brainstorm`.
> Ce document décrit *quoi* et *pourquoi*, pas *comment* : aucune décision d'architecture, de schéma
> ni d'API n'est prise ici. Conception : `design_tableau_de_bord_parametrable.md` ; étape suivante : `/sc:workflow`.
>
> Date : 2026-12-12. Déclencheur : test de la reprise Ekylibre de **Nouste Ekilili** (exploitation,
> référentiel `agri`) en vue de sa mise en test sur le staging (lot L9).
>
> Liens : prolonge `besoins_navigation.md` (07/11/2026, arborescence des menus, lots NV, déjà livrée) : cette
> arborescence reste celle de « Toutes les fonctions ». Distinct de `besoins_dashboard_visibilite_impact.md`
> (écran propre à Seconde Nature).

---

## 1. Objectif et contexte

La reprise de Nouste Ekilili est correcte, mais l'utilisateur arrive sur un écran trop chargé :

- **Tableau de bord fixe** (`frontend/src/features/dashboard/DashboardPage.tsx`) : « À traiter », échéancier
  de la semaine (exploitation), 3 à 7 indicateurs, budget, 3 graphiques (résultat, ventes, solde bancaire),
  dans un ordre imposé et identique pour tous.
- **Menu trop long** : pour une exploitation, **15 menus et 62 entrées** (Compta 15, Ventes 11, Gestion 7,
  Configuration 7…), définis dans `app/menu_config.py` selon le référentiel, le mode de tenue et le rôle.
- **20 calculettes** (fermage, MSA, micro-BA, marge brute, DEP, acomptes de TVA…) accessibles seulement par
  Outils.

**Objectif** : que chaque utilisateur voie d'abord ce qui lui sert, sans perdre l'accès au reste :

1. un **tableau de bord par utilisateur**, composé de **cellules** choisies dans un catalogue, avec un
   **tableau de bord par défaut** fourni par Lyvre ;
2. un **menu réduit** à l'essentiel, complété de **favoris** et d'un accès à **toutes les fonctions**.

## 2. Décisions prises (12/12/2026)

| # | Sujet | Décision |
|---|---|---|
| D-1 | Menu | **Menu réduit** à l'essentiel + accès « **Toutes les fonctions** » (et recherche) au reste. Le tableau de bord devient le point d'entrée. |
| D-2 | Défaut | Tableau de bord par défaut **fourni par Lyvre, par référentiel et par rôle**. Bouton « Revenir au tableau par défaut ». |
| D-3 | Mise en page | **Grille** : ajouter, retirer, déplacer, et choisir parmi **3 tailles** (petite, moyenne, large). Pas de redimensionnement libre. |
| D-4 | Calculettes | Une cellule calculette affiche **le dernier résultat utile** et ouvre la calculette complète en un clic. |
| D-5 | Portée | **Un tableau de bord par utilisateur et par structure** (les cellules dépendent du référentiel et des modules). |
| D-6 | Nombre | **Un seul** tableau de bord par utilisateur et par structure (pas d'onglets). |
| D-7 | Réglages | **Quelques réglages simples par cellule** (période, compte bancaire, activité, calculette suivie) ; le sélecteur d'exercice de la page reste commun. |
| D-8 | Favoris | L'utilisateur **épingle des favoris** dans le menu réduit depuis « Toutes les fonctions ». |
| D-9 | Catalogue (Q-1) | Catalogue du § 3 **validé**, nouvelles cellules comprises, **plus** stocks, aides PAC et emprunts. |
| D-10 | Menu essentiel (Q-3) | Exploitation : **Tableau de bord, Saisie, Banque, Ventes, Achats, Échéancier, États, Documents**, puis « Toutes les fonctions » (§ 3.3). |
| D-11 | Calculettes (Q-4) | Résultat affiché selon trois groupes (§ 3.2) ; les calculettes réglementaires affichent une **date d'échéance**. |
| D-12 | Calendrier (Q-8) | Chantier **livré avant l'arrivée de Nouste Ekilili sur le staging** : il devient un préalable du lot L9. |

## 3. Catalogue des cellules et menu essentiel

### 3.1 Cellules

Cinq familles, demandées explicitement. Les cellules marquées **(existe)** reprennent un bloc actuel du
tableau de bord ; les autres sont nouvelles (validées, D-9).

| Famille | Cellule | Disponible pour | Réglages (D-7) |
|---|---|---|---|
| **À traiter** | À traiter : trésorerie prévue négative, factures échues, brouillards anciens, bons non facturés, saisies par clé d'API, intégrations recommandées **(existe)** | tous | — |
| **Échéancier** | Échéancier de la semaine : en retard, cette semaine, à préparer, à vérifier **(existe)** | exploitation **(existe)** ; autres référentiels à confirmer (Q-2) | horizon (semaine, mois) |
| **Indicateurs** | Résultat courant **(existe)** | tous | — |
| | Facturé, encours clients, factures échues **(existe)** | si factures | — |
| | Ventes de l'exercice (Odoo), versements Stancer, adhésions **(existe)** | selon intégrations / asso | — |
| | Solde bancaire | tous | compte bancaire |
| | Budget de l'exercice **(existe)** | si budget | — |
| | TVA à payer ou crédit de TVA | assujettis | — |
| **Graphiques** | Résultat mensuel **(existe)** | tous | période |
| | Ventes mensuelles **(existe)** | si ventes | période |
| | Solde bancaire fin de mois **(existe)** | tous | compte bancaire, période |
| | Marge brute par activité | exploitation | activité, campagne |
| | Stocks : valeur du dernier inventaire et date (D-9) | exploitation | — |
| | Aides PAC de la campagne : montant estimé (D-9) | exploitation | campagne |
| | Emprunts : capital restant dû et prochaine échéance (D-9) | si emprunts | emprunt (tous ou un seul) |
| **Calculettes** | Une cellule par calculette suivie, avec son résultat (§ 3.2) | selon la calculette | calculette suivie |

### 3.2 Résultat d'une cellule calculette (D-4, D-11)

Le catalogue compte **55 calculettes** (`app/services/calculators/`) : 21 outils et 34 petits calculs
(famille 06). Elles se rangent en trois groupes selon ce que la cellule affiche :

| Groupe | Calculettes | La cellule affiche |
|---|---|---|
| **A. Tirées des données de la structure** | Acomptes de TVA du RSA, Cotisations MSA, Plafond de la DEP, Révision d'un fermage ou d'un loyer, Amortissement d'un bien, Marge brute d'une activité, Coût de revient d'un matériel, Remboursement forfaitaire agricole, Charges de sous-activité, Micro-BA ou réel, Aides PAC de la campagne | le résultat **recalculé sur les données actuelles** (comptes, registre des biens, baux, activités), avec la date de calcul ; ex. « prochain acompte de TVA : 1 240 € le 15/07 » |
| **B. Réglementaires** | Validité du Certiphyto, Mise à jour du DUER, Exonération TO-DE, Zonages de ma parcelle | une **date d'échéance** ou un état (« Certiphyto valable jusqu'au 03/2028 », « DUER à mettre à jour avant le … »), en couleur d'alerte à l'approche |
| **C. Simulations** | les 34 petits calculs (dose de semis, préparation de la cuve, débit de buse, mensualité d'un emprunt…), Solaire sur hangar, Coût d'un chantier d'entraide, Réfaction humidité, Prix d'équilibre, Gazole et GNR, Carte RPG | la **dernière simulation de l'utilisateur** (principales valeurs saisies et résultat), ou une invitation à faire le premier calcul |

- **CA-1** Pour le groupe C, Lyvre doit **conserver la dernière simulation** de chaque calculette suivie, par
  utilisateur et par structure (aujourd'hui, aucun calcul n'est conservé).
- **CA-2** Une calculette du groupe A dont les données manquent (pas de bail, pas d'exploitant MSA…) affiche ce
  qui manque et un lien pour le saisir, plutôt qu'un résultat faux.
- **CA-3** Les échéances du groupe B alimentent aussi la cellule « À traiter » quand elles approchent
  (à confirmer en conception, pour éviter un double affichage avec l'échéancier).

### 3.3 Menu essentiel (D-10)

| Référentiel | Rôle | Entrées |
|---|---|---|
| Exploitation | administrateur, trésorier, expert-comptable | Tableau de bord, Saisie, Banque, Ventes, Achats, Échéancier, États, Documents, « Toutes les fonctions » |
| Exploitation | livreur | Commandes, Bons de livraison (pas de « Toutes les fonctions » au-delà de son périmètre) |
| Association, SCI, société | tous | à définir en conception sur le même principe (8 entrées au plus), en partant de l'exploitation |

Les entrées « Configuration » restent accessibles aux administrateurs par « Toutes les fonctions » et par le menu
de l'utilisateur.

Règles du catalogue :

- **C-1** Une cellule n'est proposée que si elle a du sens pour la structure (référentiel, modules, intégrations
  activées) **et** pour le rôle de l'utilisateur (ex. le livreur ne voit pas les indicateurs financiers).
- **C-2** Une même cellule peut être ajoutée plusieurs fois avec des réglages différents (ex. deux comptes
  bancaires).
- **C-3** Une cellule devenue indisponible (intégration désactivée, module retiré, rôle changé) **disparaît
  sans erreur** du tableau de l'utilisateur et revient si la condition revient.

## 4. Exigences fonctionnelles

### Tableau de bord

- **FR-1** Le tableau de bord affiche les cellules de l'utilisateur pour la structure courante, dans son ordre
  et à leur taille (D-3, D-5).
- **FR-2** Un utilisateur qui n'a jamais modifié son tableau voit le **tableau par défaut** de son référentiel et
  de son rôle (D-2). Ce défaut est une **suggestion évolutive** : tant que l'utilisateur n'a rien modifié, il suit
  les améliorations du défaut livrées par Lyvre.
- **FR-3** Une icône **« Modifier »** passe la page en mode édition. En mode édition :
  - un **catalogue** liste les cellules disponibles (C-1), groupées par famille, avec un aperçu ou une
    description courte ;
  - l'utilisateur **ajoute** une cellule, en **retire** une, la **déplace** (glisser-déposer, et commandes
    clavier « monter / descendre »), choisit sa **taille** (petite, moyenne, large) et ses **réglages** (D-7) ;
  - **« Enregistrer »** conserve les changements, **« Annuler »** les abandonne ;
  - **« Revenir au tableau par défaut »** remplace le tableau par le défaut, après confirmation.
- **FR-4** Le sélecteur d'exercice de la page s'applique à toutes les cellules qui dépendent d'un exercice (D-7).
- **FR-5** Chaque cellule mène à l'écran détaillé correspondant (liste des factures échues, échéancier,
  calculette, rapport…).
- **FR-6** Une cellule calculette affiche le **dernier résultat utile** de la calculette suivie et la date du
  calcul ; si la calculette n'a jamais servi, elle invite à faire le premier calcul (D-4).
- **FR-7** Le tableau de l'utilisateur est **conservé d'une session à l'autre et d'un appareil à l'autre**.

### Menu réduit

- **FR-8** Le menu principal n'affiche que les **entrées essentielles** définies par Lyvre pour le référentiel et
  le rôle (D-1), plus les **favoris** de l'utilisateur (D-8).
- **FR-9** Une entrée **« Toutes les fonctions »** donne accès à l'ensemble des entrées actuelles (arborescence de
  `besoins_navigation.md`, mêmes filtres de référentiel, de tenue et de rôle), avec une **recherche par mot**.
- **FR-10** Depuis « Toutes les fonctions », l'utilisateur **épingle** ou **désépingle** une entrée ; les favoris
  sont propres à l'utilisateur et à la structure, comme le tableau de bord.
- **FR-11** Une page reste accessible par son adresse, ses liens et les cellules même si elle n'est pas dans le
  menu réduit : **réduire le menu ne retire aucun droit ni aucune fonction**, et aucune adresse ne change.
- **FR-12** La page courante reste repérable dans le menu même quand elle n'y figure pas (ex. entrée
  « Toutes les fonctions » marquée active, fil d'Ariane).
- **FR-13** Le rail d'icônes (menu replié, lot I2 de `besoins_navigation.md`) affiche le menu réduit.

### Administration

- **FR-14** Le tableau par défaut et le menu essentiel sont **définis par Lyvre**, par référentiel et par rôle,
  sans saisie de l'administrateur de la structure (D-2). L'administrateur de la structure n'impose pas de
  tableau à ses utilisateurs dans cette version (voir Q-5).

## 5. Exigences non fonctionnelles

- **NFR-1 Performance** : le tableau de bord ne doit pas être plus lent qu'aujourd'hui avec le défaut ; une cellule
  lente ne bloque pas l'affichage des autres (chargement par cellule, état « en cours » visible).
- **NFR-2 Mobile** : sur téléphone, les cellules s'empilent en une colonne dans l'ordre choisi ; le mode
  « Modifier » reste utilisable au doigt (déplacement par boutons si le glisser-déposer est malcommode).
- **NFR-3 Accessibilité** : mode édition entièrement utilisable au clavier et au lecteur d'écran (annonce des
  déplacements, libellés des boutons).
- **NFR-4 Robustesse** : une configuration enregistrée qui référence une cellule inconnue ou retirée du
  catalogue est ignorée sans erreur (C-3) ; une configuration illisible retombe sur le défaut.
- **NFR-5 Droits** : une cellule n'affiche jamais une donnée que le rôle de l'utilisateur ne permet pas de voir
  ailleurs dans Lyvre ; les permissions restent vérifiées côté serveur.
- **NFR-6 Cohérence visuelle** : charte actuelle (tuiles, pastilles d'icônes, couleurs brique / paille / lichen /
  ardoise, Mantine Charts).
- **NFR-7 Sauvegarde et transfert** : le tableau, les favoris et les simulations sont des données **de la
  structure** : ils suivent sa sauvegarde .zip, sa restauration et son transfert en production, et sont rendus à
  la bonne personne seulement (décision DT-1 de la conception, 12/12/2026).
- **NFR-8 Démo** : le mode démo (lyvre.org) montre le tableau par défaut ; une modification par un visiteur ne
  doit pas durer au-delà de sa session de démo.

## 6. Récits utilisateur et critères d'acceptation

1. **Premier accès** — *En tant qu'exploitant qui ouvre Lyvre pour la première fois, je vois un tableau de bord
   court et utile.*
   **Accepté si** le tableau par défaut d'une exploitation, rôle administrateur, tient sur un écran d'ordinateur
   portable et contient au moins À traiter, Échéancier de la semaine, Solde bancaire et Résultat courant ; et si
   le menu affiche au plus **une dizaine d'entrées** (Q-3) plus « Toutes les fonctions ».

2. **Composer son tableau** — *En tant que trésorier, j'ajoute la calculette « Acomptes de TVA » et le graphique
   des ventes, et je retire le budget.*
   **Accepté si** après « Modifier », ajout, retrait, changement de taille et « Enregistrer », le tableau est
   identique après déconnexion et sur un autre navigateur ; et si « Annuler » ne laisse aucune trace.

3. **Revenir au défaut** — *Je me suis perdu dans mes réglages, je reviens au tableau proposé par Lyvre.*
   **Accepté si** « Revenir au tableau par défaut », après confirmation, rétablit le défaut du référentiel et du rôle.

4. **Plusieurs structures** — *En tant qu'expert-comptable de deux structures, j'ai un tableau différent dans
   chacune.*
   **Accepté si** modifier le tableau de la structure A ne change pas celui de la structure B.

5. **Retrouver une fonction** — *Je cherche « fermage », qui n'est pas dans mon menu.*
   **Accepté si** « Toutes les fonctions » permet de trouver « Révision d'un fermage » par la recherche, de l'ouvrir
   et de l'épingler ; l'entrée apparaît alors dans le menu réduit.

6. **Livreur** — *En tant que livreur, je ne vois que mes commandes et bons.*
   **Accepté si** le catalogue ne propose au livreur aucune cellule financière, et que son menu réduit ne contient
   que les livraisons et commandes.

7. **Cellule devenue indisponible** — *L'administrateur désactive l'intégration Stancer.*
   **Accepté si** la cellule « Versements Stancer » disparaît sans erreur des tableaux qui la contenaient, et
   revient si l'intégration est réactivée.

8. **Mobile** — *Sur mon téléphone, je consulte et je réordonne mon tableau.*
   **Accepté si** les cellules s'empilent dans l'ordre choisi et que l'ordre se modifie sans glisser-déposer.

## 7. Questions

### Tranchées le 12/12/2026

- **Q-1 Catalogue** : oui, catalogue validé et complété de stocks, aides PAC et emprunts → D-9, § 3.1.
- **Q-3 Menu essentiel** : proposition acceptée pour l'exploitation → D-10, § 3.3.
- **Q-4 Calculettes** : résultat par groupe, date d'échéance pour les réglementaires → D-11, § 3.2.
- **Q-8 Calendrier** : livré avant l'arrivée de Nouste Ekilili sur le staging → D-12, § 9.
- **Q-6 Transfert** : oui, les réglages suivent la structure en production (conception, DT-1).

### Réglées par la conception (à revoir si besoin)

- **Q-2 Échéancier** : réservé aux exploitations, comme son API aujourd'hui.
- **Q-7 Évolution du défaut** : pastille « Nouveau » dans le catalogue pour les cellules plus récentes que la
  dernière version vue par l'utilisateur.

### Reste ouverte (hors de cette version)

- **Q-5 Admin de structure** : faut-il, plus tard, permettre à l'administrateur de la structure d'imposer ou de
  proposer un tableau à ses utilisateurs ? (Hors périmètre de cette version, D-2.)

## 8. Hors périmètre

- Plusieurs tableaux de bord ou onglets par utilisateur (D-6).
- Redimensionnement libre des cellules (D-3).
- Calculettes utilisables directement dans la cellule (D-4).
- Réorganisation de l'arborescence des menus : faite par `besoins_navigation.md`, conservée telle quelle.
- Tableau de bord « Visibilité & Impact » de Seconde Nature (`besoins_dashboard_visibilite_impact.md`).

## 9. Prochaines étapes

1. **Calendrier (D-12)** : ce chantier passe **avant** l'invitation de Nouste Ekilili (L9.3). Le plan de staging
   (« Staging de la plateforme — plan de réalisation », copie locale et Drive) doit l'inscrire comme préalable de L9.
   La recette Lyvre devra être redéployée avec la version qui le contient, et la restauration de Nouste Ekilili
   refaite ou vérifiée dessus.
2. `/sc:design` : stockage des préférences (la colonne `users.preferences` existe), catalogue des cellules côté
   serveur et client, découpage de l'API du tableau de bord par cellule, menu essentiel dans `menu_config.py`.
   Plus : conservation de la dernière simulation (CA-1) et calcul des calculettes du groupe A sur les données.
3. `/sc:workflow` : lots de réalisation (catalogue et rendu par cellule, mode « Modifier », défauts par
   référentiel et rôle, menu réduit et « Toutes les fonctions », favoris, cellules calculettes), en
   commençant par ce qui sert à une exploitation, pour tenir D-12.

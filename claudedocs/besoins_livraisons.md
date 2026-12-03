# Besoins — module Commandes et livraisons clients (commandes, bons de livraison, facturation de 1 à n livraisons)

> Statut : **besoins validés** (02/12/2026) — décisions D1 à D14 (§ 3 bis), plus de question ouverte.
> Étape suivante : `/sc:design`.
> Modèle étudié : Ekylibre (`Shipment`, `ShipmentItem`, `Delivery`, `ParcelToSaleConverter`),
> usages réels mesurés sur la sauvegarde du GAEC Douchonlai (§ 2.2).

## 1. Objectif

Permettre d'**enregistrer les commandes des clients**, de **noter ce qui part chez le client** au moment où ça part (bon de livraison), sans
prix obligatoire ni facture, puis de **facturer en une fois une ou plusieurs livraisons** d'un même
client (facture par livraison, ou facture récapitulative de la semaine ou du mois). Même principe
qu'Ekylibre, mais **sans machine à états ni gestion de stock physique**, avec un écran « À facturer »
pour ne plus oublier de livraisons.

## 2. Existant

### 2.1 Ekylibre : le modèle à reprendre et ce qu'on laisse

| Élément Ekylibre | Rôle | Dans Lyvre |
|---|---|---|
| `Shipment` (colis sortant, table `parcels`) | Bon de livraison : client, adresse, date prévue, mode (nous / tiers / transporteur), `sale_id` une fois facturé | **Repris**, simplifié |
| `ShipmentItem` | Ligne : produit physique (`source_product`), quantité, unité de conditionnement, prix HT facultatif, `sale_item_id` | **Repris** : ligne de catalogue, quantité, unité, prix facultatif |
| États `draft → ordered → in_preparation → prepared → given` | Suivi de préparation, chacun déclenchant des mouvements de stock | **Abandonné** : brouillon / livré / facturé suffit (§ 2.2) |
| Mouvements de propriété, de localisation, d'usufruit à `give` | Suivi physique des produits (traçabilité) | **Hors périmètre** : Lyvre n'a pas de stock physique, seulement l'inventaire de clôture |
| `Delivery` (tournée) | Regroupe des colis : transporteur, chauffeur, début et fin | **À trancher** (Q2) |
| `ParcelToSaleConverter` | n colis d'un même client → 1 vente ; chaque ligne de colis devient une ligne de vente ; prix pris dans le catalogue si absent | **Repris tel quel** dans le principe |
| Écriture de stock à la livraison (603/71 ↔ 3x) et écriture « livré non facturé » (`invoice_to_create_clients`, 4181) | Inventaire permanent | **Pas d'inventaire permanent** ; 4181 seulement à la clôture (Q5) |
| Nature de vente (`sale_nature`) portée par le colis | Journal, catalogue, conditions de paiement | Remplacée par le client et le catalogue de Lyvre |

### 2.2 Usages réels (GAEC Douchonlai, 2017 → 2026)

| Mesure | Valeur | Ce qu'on en tire |
|---|---|---|
| Bons de livraison | 3 667 (≈ 450 à 660 par an depuis 2024) | Saisie fréquente : elle doit être **très rapide** |
| Lignes par bon | 1 à 12, médiane ≈ 3 | Saisie en grille, ajout de ligne au clavier |
| Clients livrés | 133, les 5 premiers font 1 280 bons | **Reprendre le dernier bon du client** (copie) |
| Livraisons par facture | 1 : 35 % ; 2 à 5 : 56 % ; 6 à 13 : 9 % | La facture **groupée** est le cas courant |
| Étalement des livraisons d'une facture | ≤ 7 j : 37 % ; ≤ 31 j : 53 % ; > 31 j : 10 % | Factures hebdo et mensuelles ; > 1 mois = hors règle (§ 4.4) |
| Délai facture après la dernière livraison | 0-3 j : 49 % ; 4-15 j : 30 % ; > 15 j : 18 % | Facturer depuis la liste, par lot |
| Bons **jamais facturés** | **435** (12 %), dont 376 « livrés », répartis sur toutes les années | Le vrai problème : un écran « À facturer » et une alerte |
| États utilisés | 91 % « livré » ; 250 bons facturés restés « préparé » | Les étapes intermédiaires ne servent pas |
| Lignes sans prix au bon | 40 % | Le prix vient du catalogue à la facturation |
| Mode de livraison | « par nous » 97 %, « par un tiers » 3 % | Champ simple, transporteur rare |
| Tournées (`deliveries`) | 1 175, couvrant 1 221 bons | Peu de regroupement réel (≈ 1 bon par tournée) |
| `remain_owner` (reste propriétaire) | 196 bons | Dépôt-vente ? (Q4) |
| Factures sans livraison | 2 619 sur 3 675 | Les livraisons restent **facultatives** : la facture directe continue |

L'autre instance restaurée (Nouste Ekilili) n'utilise pas les livraisons.

### 2.3 Lyvre aujourd'hui (02/12/2026)

| Élément | Aujourd'hui | Réutilisable |
|---|---|---|
| Ventes (`sales`, `kind` devis / facture / avoir / modèle) | Numérotation `D-`, `F-`, `AV-`, lignes, PDF, Factur-X, envoi, encaissements | Facture produite à partir des bons |
| Devis → facture (`quote_id`, `sale_issue.quote_invoices`) | Un document source → une facture | Même mécanique, mais **n sources → 1 facture** |
| Catalogue (`products`) | Nom, unité, prix de vente, TVA, compte de vente, nature biens / services | Lignes du bon |
| Tiers (`entities`) | Clients, adresse de facturation et de livraison | Destinataire, adresse |
| `operation_type` de la vente | Biens / services / les deux | « Livraison de biens » posé automatiquement |
| Inventaire (`stock_lines`) | Inventaire de clôture seulement | Pas de lien (pas de stock permanent) |

## 3. Principes de simplification

1. **Trois états visibles** : *Brouillon* (modifiable) → *Livré* (figé, numéroté, PDF) → *Facturé*
   (lié à une facture). Pas d'étapes de préparation.
2. **Une seule action** pour facturer : cocher des bons dans la liste (ou « tout ce qui est à facturer
   pour ce client jusqu'au … ») → une facture brouillon pré-remplie qu'on relit avant émission.
3. **Prix facultatif au bon** : repris du catalogue à la facturation, modifiable sur la facture.
4. **Aucun effet comptable** à la livraison : seule la facture est comptabilisée (sauf Q5 à la clôture).
5. **Saisie à la volée** : depuis un téléphone, au moment du chargement ou de la remise.

## 3 bis. Décisions prises (02/12/2026)

| # | Sujet | Décision |
|---|---|---|
| D1 | Tournées (Q2) | **Pas d'objet tournée** : le bon porte le mode « par nous / par un tiers » et le nom du transporteur |
| D2 | Signature (Q3) | **Pas de signature électronique** : le PDF imprimé est signé à la main si besoin |
| D3 | Clôture (Q5) | Écriture **factures à établir** (4181 / 70x) **proposée** puis validée, extournée à l'ouverture de l'exercice suivant |
| D4 | Dépôt-vente (Q4) | **Hors périmètre** : un bon en dépôt se facture comme les autres, quantités corrigées sur la facture |
| D5 | Commandes clients (Q1) | **Gérées** : une commande facultative précède les bons de livraison (§ 4.0) ; le bon peut aussi être saisi sans commande |
| D6 | Correction d'un bon livré non facturé (Q6) | **Annulation + copie** : trace conservée, numérotation continue |
| D7 | Lignes de facture (Q7) | Choix à la facturation ; **regroupées par produit et prix** par défaut au-delà de 3 bons |
| D8 | Avoir sur une facture de livraisons (Q8) | **Ne libère pas** les bons : refacturation manuelle |
| D9 | Reprise Ekylibre (Q9) | Bons **non facturés** de l'exercice en cours, et liens bons ↔ factures pour la période reprise |
| D10 | Profil « livreur » (Q10) | **Oui** : saisir et valider des bons (et commandes) sans émettre de factures |
| D11 | Commandes permanentes (Q11) | **Oui** : une commande modèle et sa fréquence génèrent les commandes à confirmer, comme les factures récurrentes |
| D12 | Acompte à la commande (Q12) | **Non** au départ : facture d'acompte manuelle |
| D13 | Réservation de quantités (Q13) | **Non** (pas de stock physique) : simple total « commandé non livré » par produit |
| D14 | Commande passée par le client (Q14) | **Hors périmètre** (lien de commande, boutique en ligne) |

## 4. Exigences fonctionnelles

### 4.0 Commande client

- Facultative : un bon de livraison peut être créé avec ou sans commande (D5).
- Champs : client, date de commande, date de livraison souhaitée, adresse de livraison, référence du
  client (son n° de bon de commande), note ; lignes : produit ou libellé, quantité, unité, prix HT
  (catalogue par défaut).
- Création : saisie directe, **depuis un devis accepté** (le devis passe « commandé »), ou copie
  d'une commande précédente du client.
- Validation : numéro `C-AAAA-NNNN` ; PDF d'**accusé de commande** envoyable par email.
- « Préparer la livraison » : crée un bon brouillon avec les **quantités restant à livrer** ; on
  ajuste ce qui part réellement. Plusieurs bons possibles par commande (**livraisons partielles**).
- Suivi par ligne : commandé, livré, reste à livrer. États lus, pas saisis : *Brouillon* →
  *Confirmée* → *Livrée en partie* → *Livrée* ; *Soldée* quand on renonce au reliquat (motif) ;
  *Annulée* tant que rien n'est livré.
- La facture se fait toujours **depuis les bons** (ce qui est livré), jamais depuis la commande :
  la commande ne sert qu'à préparer et suivre les livraisons.
- **Commandes permanentes** (D11) : commande modèle (client, lignes) avec fréquence (hebdomadaire,
  bimensuelle, mensuelle) et jour de livraison ; les commandes dues sont créées en brouillon à
  confirmer (une seule fois par période), modifiables avant confirmation ; arrêt ou suspension.
- Vue « Commandé non livré » par produit et par semaine de livraison souhaitée (D13).
- Écran « Commandes à livrer » : commandes confirmées non entièrement livrées, triées par date de
  livraison souhaitée, en retard signalées.

### 4.1 Bon de livraison

- Champs : client (obligatoire), date de livraison (défaut : aujourd'hui), adresse de livraison
  (défaut : celle du client), mode (« par nous » / « par un tiers » + nom du transporteur), référence
  du client (bon de commande), note.
- Lignes : produit du catalogue **ou** libellé libre, quantité, unité, prix HT unitaire facultatif,
  commentaire (n° de lot, calibre…).
- Création rapide : **copier le dernier bon du client** ou un bon choisi ; ajout de ligne au clavier.
- « Valider la livraison » : attribue le numéro (`BL-AAAA-NNNN`, compteur continu par année, même
  mécanique que `F-`), fige le bon, produit le PDF.
- Un bon livré non facturé peut être **annulé** (motif), jamais supprimé ; un brouillon se supprime.
- Correction d'un bon livré non facturé : annulation et copie (garde la trace) — D6. L'annulation
  remet les quantités « à livrer » sur la commande d'origine.

### 4.2 PDF et envoi

- PDF du bon : mentions du vendeur, client, adresse, lignes (avec ou sans prix, au choix), cadre
  « Reçu par / signature » à remplir à la main (D2).
- Envoi du PDF par email au client (même mécanique que les factures).

### 4.3 Écran « À facturer »

- Liste des bons **livrés non facturés**, groupés par client, avec total estimé (prix saisis, sinon
  catalogue) et ancienneté du plus ancien bon.
- Filtres : client, période, ancienneté (> 15 j, > 30 j).
- Sélection libre de bons d'**un même client** → « Facturer » ; ou action par client « Facturer
  jusqu'au [date] ».
- Action groupée « Facturer le mois » : une facture brouillon par client pour tous ses bons du mois
  civil écoulé.
- Indicateur dans le tableau de bord : nombre et montant estimé des bons non facturés depuis plus
  de 30 jours.

### 4.4 Facture issue de livraisons

- Une facture regroupe 1 à n bons d'un **même client** ; un bon n'est facturé qu'**une fois**.
- Lignes de la facture : une ligne par ligne de bon, ou regroupées par produit et prix (défaut
  au-delà de 3 bons) — D7 ; chaque ligne garde le lien vers ses lignes de bon.
- Mentions : référence de la commande du client (son n° de bon de commande) quand elle existe.
- Mentions ajoutées : numéros et dates des bons livrés (« BL-2026-0012 du 03/11/2026 ») ; date de
  livraison, ou période de livraison pour une facture récapitulative ; adresse de livraison si
  différente de l'adresse de facturation.
- Facture récapitulative : **un même mois civil** au plus (CGI art. 289-I-2), émise au plus tard à la
  fin du mois ; si les bons couvrent plusieurs mois, l'application le signale et propose une facture
  par mois.
- La facture reste un brouillon de vente ordinaire : on peut ajouter des lignes (frais de port…),
  changer les prix, puis émettre (numéro `F-`, comptabilisation, Qonto, PDP : inchangé).
- Supprimer la facture brouillon libère les bons (ils reviennent « À facturer ») ; un **avoir** sur
  une facture émise ne libère pas les bons (D8).

### 4.5 Consultation

- Liste des bons : numéro, date, client, nb de lignes, montant estimé, état, n° de facture ;
  filtres état / client / période.
- Fiche du bon : lignes, PDF, signature, lien vers la facture.
- Fiche de la facture : liste des bons facturés (liens).
- Fiche du client : onglet ou bloc « Livraisons » (dernières, à facturer).

### 4.6 Comptabilité et clôture

- Aucune écriture à la validation du bon.
- À la clôture d'exercice : liste des bons livrés avant la date de clôture et non facturés à cette
  date (ou facturés après) ; montant HT estimé ; proposition d'écriture **factures à établir**
  (4181 / 70x, extournée au 1er jour de l'exercice suivant), validée par l'utilisateur (D3).

### 4.7 Reprise depuis Ekylibre

- Lors de la restauration d'une sauvegarde Ekylibre : reprendre les bons (`parcels` de type
  `Shipment`) **non facturés** de l'exercice en cours, et les liens bons ↔ factures de la période
  reprise (D9). Les commandes Ekylibre (`sale` à l'état `order`) ne sont pas reprises.

## 5. Exigences non fonctionnelles

- Saisie d'un bon de 3 lignes en **moins de 30 secondes** sur téléphone (copie du dernier bon).
- Écrans adaptés au téléphone (bon, liste « À facturer »).
- Numérotation `BL-` continue, sans trou après validation (annulation ≠ suppression).
- Facturation de 13 bons (cas maximal observé) en une action, sans erreur d'arrondi par rapport à la
  somme des lignes.
- Droits : profil « livreur » qui saisit et valide commandes et bons sans émettre de factures (D10).
- Nom technique : la table `orders` existe déjà (commandes du point de vente Odoo) ; les commandes
  clients devront s'en distinguer.
- Tout le module se désactive par instance (structures qui ne livrent pas : associations, SCI).

## 6. Récits utilisateur et critères d'acceptation

| # | Récit | Critères d'acceptation |
|---|---|---|
| L0 | Je prends une commande au téléphone | Commande saisie en moins d'une minute (copie de la précédente) ; accusé de commande envoyé par email ; elle apparaît dans « Commandes à livrer » à sa date |
| L0b | Je livre une commande en deux fois | « Préparer la livraison » propose le reste à livrer ; après le 1er bon la commande est « Livrée en partie », après le 2e « Livrée » ; chaque bon se facture normalement |
| L0c | Le client accepte mon devis | « Transformer en commande » reprend les lignes ; le devis passe « commandé » |
| L0d | Un magasin me commande la même chose chaque mardi | Commande permanente hebdomadaire ; chaque semaine une commande brouillon apparaît, je l'ajuste et la confirme |
| L1 | En tant que producteur, je note une livraison au moment du chargement | Bon créé depuis le téléphone, client et date par défaut ; copie du dernier bon du client ; validation → numéro `BL-` et PDF |
| L2 | Je remets le bon au client | PDF imprimable avec cadre de signature, ou envoyé par email ; bon non modifiable après validation |
| L3 | Je facture une livraison seule | Depuis le bon : « Facturer » → facture brouillon avec ses lignes, prix du catalogue si absents, mention du bon |
| L4 | Je facture toutes les livraisons du mois d'un client | « À facturer » → client → « Facturer jusqu'au 30/11 » → une facture avec les n bons, période de livraison mentionnée ; bons passés « Facturé » à l'émission |
| L5 | Je facture le mois de tous mes clients | « Facturer le mois » → une facture brouillon par client ; récapitulatif du nombre de factures créées |
| L6 | Je ne veux plus oublier de facturer | Le tableau de bord affiche les bons non facturés de plus de 30 jours ; la liste « À facturer » les trie par ancienneté |
| L7 | Je me suis trompé de bons | Supprimer la facture brouillon remet les bons « À facturer » |
| L8 | Mon comptable clôture l'exercice | Liste des bons livrés non facturés à la date de clôture avec montant estimé ; écriture 4181 proposée, validée, extournée à l'ouverture |
| L9 | Je reprends mes données Ekylibre | Les bons non facturés d'Ekylibre apparaissent dans « À facturer » après la restauration |

## 7. Réglementation à prendre en compte

- **Facture récapitulative** (CGI art. 289-I-2) : plusieurs livraisons à un même client au cours d'un
  même mois civil, facture émise au plus tard à la fin du mois.
- **Mentions** (CGI ann. II art. 242 nonies A) : date de la livraison si elle diffère de la date de
  facture ; références des bons utiles en pratique.
- **Réforme de la facturation électronique** : catégorie de l'opération (« livraison de biens », déjà
  gérée) et **adresse de livraison** si différente de l'adresse du client, nouvelles mentions
  obligatoires.
- **Délais de paiement** des produits alimentaires périssables (C. com. L441-11) : 30 jours après la
  fin de la décade de livraison — à vérifier pour l'échéance proposée (hors périmètre si non retenu).

## 8. Hors périmètre

- Stock physique, mouvements, traçabilité des lots (propriétaire, localisation).
- Étapes de préparation (commandé, en préparation, préparé).
- Réceptions fournisseurs (colis entrants) — même principe possible plus tard côté Achats.
- Tournées (D1), planning de livraison, calcul d'itinéraire.
- Signature électronique du bon (D2).
- Dépôt-vente : relevé des ventes du dépositaire, retour des invendus (D4).
- Acompte automatique à la commande (D12), réservation de quantités (D13), commande en ligne par le
  client (D14).

## 9. Questions ouvertes

Aucune : Q1 à Q14 tranchées le 02/12/2026 (D1 à D14).

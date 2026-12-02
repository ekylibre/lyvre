# Conception — Commandes et livraisons clients (commandes, bons de livraison, facturation de 1 à n livraisons)

> Statut : **lot L1 réalisé** (02/12/2026) ; lots L2 à L5 à faire. Besoins : `claudedocs/besoins_livraisons.md` (décisions D1–D14).
> Étape suivante : `/sc:implement`, lot par lot (§ 10).

## 1. Choix structurants

| # | Choix | Raison |
|---|---|---|
| C1 | **Commande client = `sales.kind = "order"`** (série `C`) | Mêmes lignes, client, totaux, PDF, envoi par email, devis → commande, et **modèles récurrents** (`kind = "template"`) déjà en place : les commandes permanentes (D11) réutilisent l'échéancier |
| C2 | **Bon de livraison = tables à part** `delivery_notes` / `delivery_note_lines` | Ni montant obligatoire ni comptabilité ; prix facultatif (40 % des lignes sans prix) ; quantité livrée ≠ quantité facturée ; écran téléphone. Le mettre dans `sales` imposerait des colonnes et des règles de facture qui n'ont pas de sens |
| C3 | **Numéro à la validation** par le compteur existant `sale_counters` : séries `C` et `BL` | Même garantie sans trou que `F-` (C2 de `design_ventes.md`) ; `SaleCounter.series` (String 4) suffit |
| C4 | **Le lien bon → facture est posé dès la facture brouillon** (`delivery_notes.invoice_id`, `ON DELETE SET NULL`) | Un bon n'est pris que par une facture ; supprimer le brouillon le libère sans code (L7) ; un avoir ne touche pas au lien (D8) |
| C5 | **État du bon lu, pas saisi** : `status` stocké ∈ `draft`, `delivered`, `canceled` ; « En facturation » / « Facturé » se lisent de la facture liée (brouillon / émise) | Trois états visibles (besoins § 3) sans synchronisation à maintenir |
| C6 | **Quantités livrées d'une commande calculées** (somme des lignes de bons livrés liées à chaque ligne de commande) ; seuls `closed` (soldée, motif) et `canceled` sont stockés | Pas de compteur à corriger quand un bon est annulé (D6) |
| C7 | **Facture produite par un service** `delivery_invoicing` sur le modèle de `sale_issue.to_invoice` : brouillon de vente ordinaire, puis émission inchangée (numéro `F-`, écriture VE, Qonto, PDP) | Aucun nouveau chemin comptable ; la facture reste modifiable avant émission |
| C8 | **Un mois civil par facture** : le service refuse un lot qui couvre plusieurs mois et renvoie le découpage proposé ; « Facturer le mois » découpe d'office | CGI art. 289-I-2 |
| C9 | **Clôture** : écriture d'inventaire **4181 / 70x / 44587** proposée depuis le module, passée par une variante multi-lignes de `closing.add_inventory`, extournée à l'ouverture comme les autres | D3 ; même mécanique que la charge à payer MSA (`msa_ventilation.post_accrual`) |
| C10 | **Rôle `delivery` (livreur)** dans `instance_memberships`, filtré par une liste blanche d'endpoints dans `app/api/__init__.py` | D10 ; même emplacement que la lecture seule de l'expert-comptable |
| C11 | **Module activable par instance** (`instances.has_deliveries`, base méta) → fonctionnalité `deliveries` dans la session, menus conditionnés | Associations et SCI ne voient rien (besoins § 5) ; même mécanique que `has_associates` |
| C12 | Chemins **`/customer-orders`** (API et SPA) pour les commandes clients | `/orders` est déjà celui des commandes Odoo (point de vente) |

## 2. Données (base de l'instance, migration Alembic)

### 2.1 Commandes : colonnes ajoutées à `sales` et `sale_lines`

`sales.kind` gagne `order`. Statuts d'une commande : `draft` → `confirmed` → (`closed` | `canceled`).
« Livrée en partie » et « Livrée » se calculent (C6).

| Table | Colonne | Type | Rôle |
|---|---|---|---|
| `sales` | `requested_date` | Date, null | Date de livraison souhaitée (commande) |
| `sales` | `order_id` | FK `sales.id`, SET NULL | Facture → commande d'origine (renseignée si tous ses bons viennent d'une même commande ; information seulement) |
| `sales` | `closed_reason` | Text, null | Motif du solde d'une commande (reliquat abandonné) |
| `sales` | `delivery_address` | Text (JSON), null | Adresse de livraison figée (commande ; facture si différente de celle du client : mention de la réforme) |
| `sale_lines` | — | — | Inchangée : les lignes de commande sont des `SaleLine` |

Devis → commande : `sales.quote_id` existant ; le devis passe à un nouveau statut `ordered` (« Commandé »)
dans `QUOTE_STATUS_LABELS`.

### 2.2 Bons de livraison

**`delivery_notes`**

| Colonne | Type | Rôle |
|---|---|---|
| `id` | PK | |
| `status` | String(10) | `draft`, `delivered`, `canceled` |
| `number` | String(20), unique, null | `BL-AAAA-NNNN`, attribué à la validation |
| `series_year`, `series_seq` | Integer, null | Comme `sales` |
| `entity_id` | FK `entities.id`, RESTRICT, index | Client |
| `order_id` | FK `sales.id` (kind `order`), SET NULL, index | Commande d'origine (facultative) |
| `delivered_on` | Date, not null, index | Date de livraison (défaut : aujourd'hui) |
| `delivery_address` | Text (JSON) | Adresse figée à la validation (défaut : livraison du client, sinon son adresse) |
| `mode` | String(8) | `own` (par nous) ou `carrier` (par un tiers) |
| `carrier_name` | String(200), null | Transporteur (D1) |
| `customer_reference` | String(100), null | N° de bon de commande du client |
| `note` | Text, null | |
| `show_prices` | Boolean, défaut faux | Prix imprimés sur le PDF |
| `invoice_id` | FK `sales.id`, SET NULL, index | Facture (brouillon ou émise) qui reprend le bon (C4) |
| `canceled_reason` | Text, null | Obligatoire pour annuler un bon livré |
| `copied_from_id` | FK `delivery_notes.id`, SET NULL | Bon d'origine d'une correction (D6) |
| `pdf_path` | String(300), null | PDF produit à la validation |
| `source` | String(10), défaut `app` | `app` ou `ekylibre` (reprise) |
| `external_ref` | String(40), null | N° Ekylibre du colis repris |
| `delivered_at`, `created_at`, `updated_at` | DateTime | |
| `created_by_id` | Integer, null | Utilisateur (base méta) : trace du livreur |

**`delivery_note_lines`**

| Colonne | Type | Rôle |
|---|---|---|
| `id` | PK | |
| `note_id` | FK `delivery_notes.id`, CASCADE, index | |
| `position` | Integer | |
| `product_id` | FK `products.id`, SET NULL | Produit du catalogue, ou libellé libre |
| `label` | String(300), not null | |
| `description` | Text, null | Lot, calibre… |
| `quantity_milli` | Integer, not null | Comme `sale_lines` |
| `unit` | String(20), null | |
| `unit_price_cents` | Integer, **null** | Prix facultatif (besoins § 3.3) |
| `order_line_id` | FK `sale_lines.id`, SET NULL, index | Ligne de commande livrée (C6) |
| `invoice_line_id` | FK `sale_lines.id`, SET NULL, index | Ligne de facture qui la reprend (n lignes de bon → 1 ligne regroupée, D7) |

Index : `(status, invoice_id)` pour « À facturer » ; `(entity_id, delivered_on)`.

### 2.3 Commandes permanentes : colonnes ajoutées à `recurrences`

| Colonne | Type | Rôle |
|---|---|---|
| `target_kind` | String(8), défaut `invoice` | `invoice` (existant) ou `order` |
| `weekday` | Integer, null | Jour de livraison 0–6, pour les fréquences hebdomadaires |

`FREQUENCIES` gagne `weekly` (Hebdomadaire) et `biweekly` (Toutes les deux semaines). Le modèle reste un
`Sale` `kind = "template"` ; `recurrence.prepare_due` crée un brouillon de `kind = target_kind`, avec
`requested_date` = date de l'échéance. Idempotence inchangée (`sale_occurrences`, par période).

### 2.4 Clients

`entities` gagne une adresse de livraison facultative : `delivery_line1`, `delivery_line2`,
`delivery_postal_code`, `delivery_city` (null = adresse principale).

### 2.5 Base méta

| Table | Changement |
|---|---|
| `instances` | `has_deliveries` Boolean, défaut faux |
| `instance_memberships` | Rôle `delivery` ajouté à `ROLES` (« Livreur ») |

## 3. Règles métier

### 3.1 Bon de livraison

- **Brouillon** : tout se modifie ; suppression possible.
- **Valider** (`deliver`) : contrôles (client, au moins une ligne, quantités > 0, quantités ≤ reste à
  livrer **avertissement seulement** si commande), numéro `BL-` sous verrou (C3), adresse figée, PDF,
  commit unique. Échec → rien n'est consommé.
- **Annuler** un bon livré : seulement s'il n'est lié à aucune facture ; motif obligatoire ; le numéro
  reste (C3) ; les quantités reviennent « à livrer » sur la commande (C6).
- **Corriger** (D6) : annulation + nouveau brouillon copié (`copied_from_id`).
- **Copier** : depuis le dernier bon du client (`GET /delivery-notes/last?entity_id=`) ou un bon choisi.

### 3.2 Commande

- **Confirmer** : numéro `C-` sous verrou, PDF « Accusé de commande », envoi facultatif.
- **Préparer la livraison** : bon brouillon dont chaque ligne reprend une ligne de commande avec la
  quantité **restant à livrer** (> 0), son prix et `order_line_id`.
- **Reste à livrer** d'une ligne = quantité commandée − Σ quantités des lignes de bons `delivered` liées.
- **État affiché** : `confirmed` + rien livré → « Confirmée » ; une partie → « Livrée en partie » ;
  tout → « Livrée » ; `closed` → « Soldée » (motif) ; `canceled` → « Annulée » (seulement si aucun bon
  livré).
- Une commande confirmée se modifie tant que rien n'est livré ; ensuite seules les quantités en plus
  (avenant) ou le solde.

### 3.3 Facturation (`delivery_invoicing`)

Entrée : identifiants de bons. Contrôles : tous `delivered`, sans `invoice_id`, même client, **même
mois civil** de `delivered_on` (sinon erreur 409 avec le découpage proposé par mois).

1. Prix de chaque ligne de bon : prix du bon → prix de la ligne de commande → `products.sale_price_cents`
   → absent (ligne à 0, avertissement renvoyé : la facture brouillon le signale).
2. Regroupement (D7) : `group = auto` (défaut : regroupé au-delà de 3 bons), `lines` ou `grouped`.
   Clé de regroupement : (produit, libellé, unité, prix, TVA, compte) ; quantités additionnées.
3. Facture brouillon (`Sale kind = invoice`) : client, `operation_type = goods`, `issue_date` =
   aujourd'hui (au plus tard la fin du mois des livraisons, sinon avertissement), échéance selon les
   réglages, `service_start` / `service_end` = première / dernière date de livraison, `purchase_order`
   = références client distinctes, `delivery_address` si différente de l'adresse du client,
   `order_id` si une seule commande. Lignes : TVA et compte du produit, comme `sale_entry.parse_lines`.
4. Liens : `delivery_notes.invoice_id`, `delivery_note_lines.invoice_line_id`.
5. Mentions au PDF de la facture : « Livraisons : BL-2026-0012 du 03/11/2026, BL-2026-0015 du
   10/11/2026 » (lues des bons liés) ; « Période de livraison : du … au … » si plusieurs dates.

« Facturer le mois » (`bill_month(year, month)`) : pour chaque client ayant des bons du mois non
facturés, une facture brouillon ; renvoie le nombre de factures et les avertissements.

Modification d'une facture brouillon issue de bons : libre (lignes ajoutées, prix changés). Lignes
supprimées : le lien `invoice_line_id` passe à NULL, le bon reste lié à la facture (il est facturé,
même à 0 ; à l'utilisateur de retirer le bon s'il le veut : action « Retirer ce bon », qui supprime
ses lignes de la facture et libère le bon).

### 3.4 Clôture (D3)

- **Proposition** (`delivery_closing.accrual(fy)`) : bons `delivered` avec `delivered_on ≤ fy.end_date`
  et sans facture **émise** datée ≤ `fy.end_date`. Montant HT par compte de vente (prix résolu comme en
  3.3), TVA par taux si l'exercice est assujetti.
- **Écriture** : D 4181 (TTC) / C 70x (HT, par compte) / C 44587 (TVA), datée du dernier jour,
  `source = inventory`, `source_ref = "delivery_accrual"`, extournée à l'ouverture (mécanique de
  `add_inventory`, généralisée en `closing.add_inventory_lines(fy, kind, lines, label, source_ref)`).
- **Contrôle de clôture** (`closing.checks`) : « Bons livrés non facturés à la clôture sans facture à
  établir » (anomalie), lien vers la liste filtrée.
- Suppression et recalcul comme `msa_ventilation.delete_accrual`.

## 4. Numérotation

- `sale_issue.SERIES` gagne `order: "C"` et `delivery_note: "BL"` ; `next_number` est réutilisé tel quel.
- Année = année civile de la date de confirmation (commande) ou de `delivered_on` (bon).
- Bons repris d'Ekylibre : `number` = numéro Ekylibre, `series_*` NULL (la série n'avance pas), comme
  les factures Qonto.

## 5. PDF

Gabarits WeasyPrint à côté de ceux des factures (`sale_documents`) :

| Document | Contenu |
|---|---|
| Accusé de commande `C-` | Vendeur, client, adresse de livraison, date souhaitée, lignes avec prix et totaux, référence client |
| Bon de livraison `BL-` | Vendeur, client, adresse de livraison, date, mode / transporteur, lignes (prix si `show_prices`), commande d'origine, cadre « Reçu par — date — signature » (D2) |

Pas de Factur-X pour ces documents. Envoi par email : `sale_issue.send` étendu aux commandes (même
table `sale_emails`) ; pour les bons, `delivery_emails` sur le même modèle, ou `sale_emails` avec une
colonne `delivery_note_id` — retenu : **colonne nullable `delivery_note_id`** dans `sale_emails`
(`sale_id` devient nullable, contrainte « l'un ou l'autre »).

## 6. Rôle livreur (C10)

- Liste blanche d'endpoints pour `delivery` : session, lecture des clients et du catalogue, commandes
  (lecture, création, confirmation, préparer la livraison), bons (tout sauf facturer), PDF, envoi d'un
  bon. Tout le reste : 403 `delivery_scope`.
- `access.permissions` renvoie `{"write": true, "scope": "delivery"}` ; la SPA n'affiche que le menu
  Livraisons et un écran d'accueil « Livraisons du jour ».
- Le rôle n'est proposé dans la gestion des membres que si `has_deliveries`.

## 7. Services (backend)

| Module | Rôle |
|---|---|
| `delivery_notes` | Brouillon (création, copie, depuis une commande), validation, annulation, correction, dernier bon du client, PDF |
| `customer_orders` | Commande : création (directe, copie, depuis un devis), confirmation, reste à livrer, état calculé, solde, annulation ; vue « commandé non livré » par produit et semaine (D13) |
| `delivery_invoicing` | Résolution des prix, regroupement, contrôle du mois, facture brouillon, `bill_month`, retrait d'un bon |
| `delivery_closing` | Proposition et écriture 4181, contrôle de clôture |
| `recurrence` | `target_kind`, fréquences hebdomadaires, `prepare_due` crée des commandes |
| `ekylibre.importer` | Étape `step_shipments` (§ 9) |

## 8. API (préfixe `/api/v1`)

| Ressource | Routes |
|---|---|
| Bons | `GET/POST /delivery-notes?status=&entity_id=&from=&to=&to_invoice=1` ; `GET/PATCH/DELETE /delivery-notes/<id>` (brouillon) ; `POST /delivery-notes/<id>/deliver` ; `POST /delivery-notes/<id>/cancel` `{reason}` ; `POST /delivery-notes/<id>/correct` ; `POST /delivery-notes/<id>/copy` ; `GET /delivery-notes/last?entity_id=` ; `GET /delivery-notes/<id>.pdf` ; `POST /delivery-notes/send` `{ids, to?}` |
| À facturer | `GET /delivery-notes/to-invoice` (groupé par client : bons, total estimé, ancienneté) ; `POST /delivery-notes/invoice` `{ids, group}` → facture ou 409 `{split: [{month, ids}]}` ; `POST /delivery-notes/bill-month` `{year, month}` ; `POST /sales/<id>/release-note` `{note_id}` |
| Commandes | `GET/POST /customer-orders?status=&entity_id=` ; `GET/PATCH/DELETE /customer-orders/<id>` ; `POST /customer-orders/<id>/confirm` ; `POST /customer-orders/<id>/prepare-delivery` → bon brouillon ; `POST /customer-orders/<id>/close` `{reason}` ; `POST /customer-orders/<id>/cancel` ; `POST /sales/<id>/to-order` (devis) ; `GET /customer-orders/to-deliver` ; `GET /customer-orders/backlog?from=&to=` (commandé non livré par produit et semaine) ; `GET /customer-orders/<id>.pdf` |
| Commandes permanentes | Routes `recurrences` existantes avec `target_kind = order` ; `GET /customer-orders/due` (prépare puis liste les commandes à confirmer) |
| Clôture | `GET /fiscal-years/<id>/delivery-accrual` ; `POST` (passer) ; `DELETE` (supprimer) |
| Réglages | `PATCH /instances/<id>` `{has_deliveries}` (administrateur) |

Nommage (C12) : `/orders` est déjà pris par les commandes du point de vente Odoo (API `app/api/odoo.py`
et écrans `features/odoo`) ; les commandes clients utilisent donc **`/customer-orders`** (API et SPA).

## 9. Reprise Ekylibre (D9)

Étape `step_shipments` après `step_sales`, dans `app/services/ekylibre/importer.py` :

- Lecture : `parcels` (`type = 'Shipment'`), `parcel_items` (ajouter les deux tables à
  `data.py`), dans la période reprise.
- Bon repris si : facturé (`sale_id` dans `ctx.sales`) → `status = delivered`, `invoice_id` posé, lien
  de ligne par `sale_item_id` quand la ligne de vente a été reprise ; **non facturé** et
  `planned_at` dans l'exercice en cours → `status = delivered` (s'il était `given` / `prepared`) ou
  `draft` sinon. Les autres non facturés (années anciennes) sont **comptés et listés dans le rapport**,
  pas repris.
- Ligne : `variant` → produit du catalogue par nom (création si absent, comme les achats), quantité
  `conditioning_quantity` (sinon `population`), unité, prix `unit_pretax_sale_amount` si non nul.
- `source = ekylibre`, `external_ref` = n° Ekylibre ; `has_deliveries` activé si au moins un bon repris.
- Rapport : nombre de bons repris (facturés / à facturer), bons anciens non facturés écartés, avec le
  montant estimé.

## 10. Écrans (SPA, `frontend/src/features/deliveries`)

| Écran | Contenu |
|---|---|
| Livraisons › Bons `/delivery-notes/` | Liste (état, client, période, « à facturer ») ; sélection → Facturer, Envoyer |
| Bon `/delivery-notes/<id>` | Saisie en grille (éditeur de lignes des ventes en mode « prix facultatif »), Valider, PDF, Envoyer, Annuler, Corriger ; lien commande et facture |
| Nouveau bon `/delivery-notes/new` | Client → propose « Reprendre le dernier bon » et les commandes à livrer du client ; **mise en page téléphone** |
| Livraisons › À facturer `/delivery-notes/to-invoice` | Groupé par client, total estimé, ancienneté ; « Facturer jusqu'au… », « Facturer le mois » ; choix du regroupement |
| Livraisons › Commandes clients `/customer-orders/` | Liste, état calculé, date souhaitée, en retard ; fiche avec reste à livrer par ligne, Préparer la livraison, Solder |
| Livraisons › À livrer `/customer-orders/to-deliver` | Commandes confirmées non livrées par date souhaitée ; vue « Commandé non livré » par produit et semaine |
| Livraisons › Commandes permanentes | Liste des échéanciers `target_kind = order` (écran des factures récurrentes réutilisé) ; « À confirmer » |
| Facture (existante) | Bloc « Bons livrés » (liens, « Retirer ce bon ») |
| Devis (existant) | Bouton « Transformer en commande » |
| Fiche client | Bloc Livraisons : dernières, à facturer ; adresse de livraison |
| Clôture › Inventaire | Carte « Factures à établir (livraisons) » : montant proposé, Passer / Supprimer |
| Tableau de bord | Tuile « Bons non facturés > 30 j » (nombre, montant estimé) |
| Accueil livreur | Livraisons du jour : commandes à livrer aujourd'hui, Nouveau bon |

Menu : **Livraisons** (fonctionnalité `deliveries`) : Bons, À facturer, Commandes clients, À livrer, Commandes
permanentes.

## 11. Lots

| Lot | Contenu | Récits |
|---|---|---|
| **L1** | Module activable, adresse de livraison du client, bons (saisie, copie, validation, numéro `BL-`, PDF, annulation, correction), facturation de 1 à n bons (mois civil, regroupement, prix du catalogue), écran À facturer, « Facturer le mois », bloc Bons livrés sur la facture | L1, L2, L3, L4, L5, L7 |
| **L2** | Commandes : saisie, copie, depuis un devis, confirmation `C-`, accusé de commande, préparer la livraison, reste à livrer, état calculé, solde, À livrer, commandé non livré | L0, L0b, L0c |
| **L3** | Commandes permanentes (fréquences hebdomadaires, `target_kind`, À confirmer) | L0d |
| **L4** | Clôture 4181 (`add_inventory_lines`, contrôle), tuile du tableau de bord, rôle livreur et accueil livreur, envoi des bons par email | L6, L8 |
| **L5** | Reprise Ekylibre (`step_shipments`), essai sur la sauvegarde du GAEC Douchonlai ; documentation `doc/livraisons.md`, E2E | L9 |

L5 peut passer juste après L1 pour tester le module sur les données réelles du GAEC.

## 12. Tests

- pytest : numérotation `BL-` / `C-` sans trou (échec de validation → pas de numéro consommé) ;
  bon livré non modifiable ; annulation interdite si facturé ; facture de n bons : totaux = somme des
  lignes, regroupement, prix résolus dans l'ordre, refus multi-mois avec découpage ; suppression de la
  facture brouillon → bons libérés ; avoir → bons toujours facturés ; reste à livrer après livraisons
  partielles et annulation ; commandes permanentes hebdomadaires idempotentes ; écriture 4181
  équilibrée et extournée ; rôle livreur : 403 hors liste blanche, facturation refusée ; reprise
  Ekylibre sur un extrait de la sauvegarde du GAEC (bons facturés liés, non facturés de l'exercice).
- Non-régression : les requêtes sur `sales` sans filtre de `kind` (§ 13) ne voient pas les commandes.
- Vitest : saisie d'un bon (copie du dernier, ajout de ligne au clavier), À facturer (sélection,
  découpage par mois), préparer la livraison.
- E2E : commande → 2 bons partiels → « Facturer le mois » → émission → PDF avec les mentions des bons.

## 13. Risques et points d'attention

| Risque | Parade |
|---|---|
| `sales.kind = order` vu par des requêtes qui ne filtrent pas `kind` (18 requêtes, dont `recurrence.issue_batch` qui **émettrait** une commande, `agent_tools`, `documents`) | Revue des 18 requêtes au lot L2 ; `issue_batch` et `sale_issue.issue` refusent `kind = order` ; test de non-régression |
| Confusion avec les commandes Odoo (table `orders`, menu « Commandes » d'Odoo) | Chemins `/customer-orders` (C12) ; menu Livraisons › « Commandes clients » |
| Facture brouillon modifiée après coup (lignes supprimées, bon toujours lié) | Action explicite « Retirer ce bon » ; avertissement sur la facture si un bon lié n'a plus de ligne |
| Prix absents partout (ni bon, ni commande, ni catalogue) | Ligne à 0 et avertissement bloquant à l'émission (`issue_problems`) tant que le prix est nul |
| Facture récapitulative émise après la fin du mois | Avertissement (pas de blocage : le retard de facturation reste possible, il est seulement irrégulier) |
| Volume (≈ 650 bons par an, 13 bons par facture) | Index § 2.2 ; aucun calcul lourd (reste à livrer calculé par commande, pas globalement) |
| Rôle livreur oublié dans une nouvelle route | Liste **blanche** (tout est refusé par défaut) |

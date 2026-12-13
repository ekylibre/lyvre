# Changelog — Lyvre

<!-- Fichier généré à partir de data/changelog.yml : ne pas le modifier à la main,
     lancer `python scripts/release.py build`. -->

Versions au format calendaire `AAAA.MM.N` (année, mois, numéro dans le mois). Les mêmes
nouveautés s'affichent dans l'application (menu utilisateur › Nouveautés).

## 2026.12.5 — Tableau de bord à votre main (13/12/2026)

### Nouveautés

- Calculettes au tableau de bord — ajoutez une cellule par calculette. Celles qui se remplissent avec vos données (acomptes de TVA, fermage, MSA…) sont recalculées à chaque affichage ; les autres reprennent votre dernière simulation, recalculée avec les barèmes du jour. Certiphyto et DUER affichent leur échéance, en couleur quand elle approche ou est dépassée. — *type de cellule calculator (réglage code) ; user_settings.calculator_inputs mémorise les valeurs saisies après chaque calcul réussi (session en démo, 64 Ko) ; Result.due ; calculettes cartographiques non recalculées (REMOTE).*
- Nouvelles cellules du tableau de bord — trésorerie (un compte ou tous), TVA due, stocks, aides PAC de la campagne, emprunts (restant dû et prochaine échéance) et marges par activité ; les graphiques peuvent couvrir les 12 derniers mois plutôt que l'exercice, et le solde bancaire se limiter à un compte. Chaque cellule montre la valeur de son écran de détail. — *app/services/dashboard/cells/finance.py ; réglages period (fy | rolling12), bank_account_id, loan_id, campaign, activity_id ; app.queries.dashboard.Period et rolling12 (écritures par date, hors à-nouveaux et clôture).*
- Tableau de bord à votre main — « Modifier » permet d'ajouter, retirer, déplacer et redimensionner les cellules du tableau de bord (glisser-déposer, flèches sur téléphone, clavier) ; « Enregistrer » le garde pour vous et pour cette structure, « Revenir au tableau par défaut » rétablit celui que Lyvre propose. — *PUT et DELETE /api/v1/dashboard/layout (validation layout.validate, 422 par cellule), GET /api/v1/dashboard/settings-options ; session Flask en démo ; @dnd-kit/core et @dnd-kit/sortable.*

### Améliorations

- Nouveau tableau de bord par défaut, plus court — « À traiter », trésorerie et résultat en tête ; pour une exploitation, l'échéancier de la semaine et la TVA due ; pour une association, les adhésions et le budget. Si vous avez déjà composé votre tableau, il ne change pas. Deux fiches d'aide expliquent comment personnaliser le tableau et retrouver une fonction du menu. — *app/services/dashboard/defaults.py (design § 6.1) ; GET /api/v1/dashboard retiré au profit des cellules ; fiches doc/support LY-08 et LY-09 ; doc/multi_tenant.md (user_settings).*
- Menu réduit — la barre latérale ne garde que l'essentiel pour votre type de structure (saisie, banque, ventes, achats, éditions, documents…), puis vos favoris. « Toutes les fonctions » liste toutes les pages avec une recherche (calculettes comprises), et une épingle par page pour l'ajouter au menu. Aucune page ne disparaît ; adresses, liens et recherche Ctrl+K restent inchangés. — *menu_config.ESSENTIALS et essential_keys ; session nav_essential et nav_favorites (user_settings, session Flask en démo) ; PUT /api/v1/me/nav-favorites ; page /fonctions (functions.index) ; calculettes en entrées du menu Outils (clés calc:<code>).*

## 2026.12.4 — Invitations par Ekylibre (12/12/2026)

### ⚠️ Action requise

- Hébergeur — sur la plateforme Ekylibre, réglez BILLING_ACCESS_API_KEY (ak_test_ en recette, ak_live_ en production, sinon Lyvre refuse de démarrer) pour que « Donner un accès » passe par billing.

### Nouveautés

- Inviter sur la plateforme Ekylibre — « Donner un accès » crée au besoin le compte Ekylibre de la personne et lui envoie l'invitation (vérifier l'adresse, choisir son mot de passe) ; elle n'a plus besoin qu'Ekylibre lui ouvre Lyvre à part. Retirer l'accès le coupe aussi côté Ekylibre. — *app/services/billing_access.py → POST/DELETE billing /internal/access/farms/{farm_id}/grants avant le membre local (BILLING_ACCESS_API_KEY, ak_test_/ak_live_) ; route de provisioning GET /accounts/{farm_id}/members (rapprochement de billing).*

## 2026.12.3 — Libre-service et plateforme Ekylibre (11/12/2026)

### ⚠️ Action requise

- Hébergeur — ZAMMAD_HELP_URL s'affiche maintenant dans tous les environnements, plus seulement en recette. La clé BILLING_SUPPORT_API_KEY doit correspondre à l'environnement (sk_test_ en recette, sk_live_ en production), sinon Lyvre refuse de démarrer ; en production, ne réglez pas BILLING_SUPPORT_* tant que billing ne sert le formulaire d'aide qu'en mode test.

### Nouveautés

- Connexion par le compte Ekylibre — sur la plateforme Ekylibre, on entre dans Lyvre avec son compte Ekylibre ; un collaborateur s'invite depuis Configuration › Accès avec son adresse e-mail, sans mot de passe, et retrouve son accès à sa première connexion. « Changer mon mot de passe » n'est plus proposé dans ce cas. — *app/oidc.py (Authlib, lien par issuer et sub, groupe app:lyvre) ; provisioning par billing (doc/provisioning.md) ; instance_access.add_member sans mot de passe quand password_login_admin_only ; session ekylibre_accounts.*
- Aide — un lien « Aide » et un formulaire d'aide identifié (le message arrive au support avec votre structure) s'affichent quand l'hébergement les propose, en recette comme en production. — *SupportHelp (ex-StagingSupport) ; POST /api/v1/support/tickets relayé vers billing ; HELP_URL (ex-STAGING_HELP_URL).*
- Passer en partie double — l'administrateur de la structure passe lui-même de la comptabilité simplifiée à la partie double, depuis Configuration › Structure (associations et exploitations agricoles) ; le passage est irréversible. — *POST /api/v1/organization/double-entry (admin d'instance) ; app/services/bookkeeping_mode.py partagé avec la fiche Instance, désormais ouverte à agri.*
- Télécharger une sauvegarde — l'administrateur de la structure télécharge depuis Configuration › Structure une sauvegarde .zip de sa structure (comptabilité et pièces jointes) ; rien n'est conservé sur le serveur. — *GET /api/v1/organization/backup ; instance_backup.export_archive (fichier temporaire, envoi par morceaux) ; restauration toujours réservée à l'administrateur global.*
- Défaire un rapprochement — depuis la fiche d'une écriture rapprochée, la liste des transactions d'un compte ou le bandeau des opérations annulées par la banque, avec confirmation. — *components/bank/unreconcile.ts → POST /api/v1/reconciliations/delete ; l'API de l'écriture renvoie bank_transaction_ids.*

### Améliorations

- Import OFX — les règles de catégorisation s'appliquent aux opérations importées, comme pour Qonto ; le résultat de l'import indique combien d'opérations elles ont traitées. — *app/api/imports.py → rules_engine.apply_rules après le règlement des factures ; rules_matched, rules_posted.*
- Documentation utilisateur — une fiche par question (démarrer, banque, saisie, clôture), base de l'aide en ligne du support Ekylibre. — *doc/support/ (LY-xx, en-tête YAML, statut brouillon ou publie) ; tests/test_doc_support.py.*

### Corrections

- Comptes et caisses — le solde comptable compte la reprise des soldes du premier exercice et s'arrête à la même date que le solde bancaire : l'écart affiché entre les deux est maintenant juste. — *cash._counted (à-nouveaux du premier exercice seulement, comme dep._balance) ; bank_balance.balance_date ; champ balance_at.*
- Textes — la page Catégories cite le plan agricole pour une exploitation, le lettrage est indiqué dans Compta › Écritures (onglet Lettrage) et le message d'import d'une caisse renvoie vers Banque › Comptes et caisses.

## 2026.12.2 — Restauration Ekylibre plus complète (05/12/2026)

### Améliorations

- Restauration d'une sauvegarde Ekylibre — elle reprend aussi l'e-mail des clients et fournisseurs (les autres adresses passent en copie des envois de factures) et leurs téléphones, la caisse en espèces, les articles vendus comme produits de vente (unité, dernier prix, compte et TVA) et le PDF des factures émises par Ekylibre : la facture ouverte dans Lyvre est celle qui a été envoyée. — *mapping._contacts (email, billing_emails, notes) ; step_bank cash_box → BankAccount kind cash ; step_sales produits par variant_id ; data.documents_by_key et sale_documents (clé = numéro de la pièce), importer._sale_files (sale.pdf_path, plus ancienne impression).*

## 2026.12.1 — Éditions comptables, emprunts, livraisons et pièces justificatives (05/12/2026)

### Nouveautés

- Pièces justificatives des écritures — un PDF ou une photo se joint à une écriture depuis sa fiche, même validée ou d'un exercice clôturé, sans rien changer aux montants ; les pièces de l'achat, du décompte ou de la vente d'origine s'y affichent aussi. La liste des écritures montre le nombre de pièces et filtre les écritures « sans pièce » (hors à-nouveaux et écritures de clôture). Une pièce se retire avec un motif ; elle reste conservée et l'administrateur la retrouve dans l'historique. L'archive pour l'expert-comptable emporte les pièces. — *table entry_attachments (migration e8f0a2c4b6d9), services/entry_attachments.py, routes /api/v1/entries/<id>/attachments (dépôt, retrait, fichier), filtre pieces=missing ; accountant_archive pieces/ et pieces/index.csv (issue #3, PR #26).*
- Pièces en masse — Écritures › « Déposer des pièces » rattache des fichiers ou des archives zip aux écritures de l'exercice d'après leur nom, qui reprend la référence de pièce (F123.pdf, F123-2.pdf…). Un écran de contrôle montre les pièces appariées, celles qui visent plusieurs écritures (à choisir) et celles sans écriture (à rechercher) ; rien n'est rattaché avant « Rattacher ». La reprise d'un FEC accepte aussi une archive « FEC + pièces » : les pièces sont jointes après l'import. — *services/piece_matching.py, POST /api/v1/fiscal-years/<id>/attachments/match et /attach, zip accepté par /api/v1/imports/fec (issue #3, PR #27).*
- Éditions comptables — chaque édition (balance, grand livre, bilan, compte de résultat, SIG, biens vivants) s'exporte en PDF, Excel, LibreOffice ou CSV, avec l'en-tête officiel, la pagination et les reports d'une page à l'autre. Nouvelles éditions : journaux et journal centralisateur, balance âgée des clients et fournisseurs, liste des immobilisations avec rapprochement avec la comptabilité, simulation des amortissements sur cinq ans, détail des stocks et compte de résultat détaillé. — *GET /api/v1/reports/<édition>/export.<format> et /view (WeasyPrint, rendu par paquets parallèles), écran générique /reports/editions/<édition> (lots B et D, PR #16 et #18).*
- Export FEC à tout moment — Éditions › Export FEC produit le fichier d'un exercice ouvert, brouillards compris, sans valider aucune écriture ; le fichier est alors marqué provisoire. Une synthèse (lignes, totaux, anomalies) précède le téléchargement ; une vue tableur de contrôle est aussi proposée. — *page /reports/fec, numérotation provisoire annulée après production, fichier figé servi après clôture définitive (lot C, PR #17).*
- Plaquette des comptes annuels — un seul PDF avec couverture, sommaire, identification de la structure et états N / N-1 (compte de résultat, bilan, SIG, compte de résultat détaillé, immobilisations, amortissements, échéancier des emprunts, stocks), pages optionnelles (balance, grand livre, journaux, balance âgée). Après la clôture définitive, l'administrateur l'archive ; elle est ensuite servie telle quelle. — */reports/plaquette, POST /api/v1/reports/plaquette/archive, empreinte SHA-256 sur l'exercice (migration d5f7a9b1c3e5) (lot E, PR #19).*
- Annexe des comptes annuels — faits marquants, règles et méthodes, événements postérieurs et commentaire de gestion se rédigent à la main ou se pré-rédigent à la demande par l'assistant, à partir des seuls chiffres de l'exercice ; l'origine de chaque section reste affichée. Validée, l'annexe entre dans la plaquette. — *table annex_sections, fiscal_years.annex_validated_*, assistant_conversations.purpose (migration e6a8b0c2d4f6) (lot F, PR #20).*
- Emprunts — registre des emprunts (capital, taux, périodicité, différé partiel ou total, assurance, comptes 16, 66 et 61-62), tableau d'amortissement calculé ou collé depuis celui de la banque, rapprochement de l'exercice avec les comptes, et échéancier pluriannuel dans les éditions et la plaquette. La restauration d'une sauvegarde Ekylibre reprend les emprunts. — *tables loans et loan_installments (migration f7b9c1d3e5a7), pages /loans/, édition echeancier, step_loans de la restauration Ekylibre (F7a et F7b, PR #22 et #23).*
- Livraisons — module à activer dans Structure : bons de livraison numérotés, saisis au téléphone, facturés à plusieurs sur une seule facture ou en facturation mensuelle ; commandes clients et commandes permanentes (hebdomadaires ou bimensuelles) avec les écrans « À livrer » et « À facturer » ; livraisons non facturées comptabilisées à la clôture ; rôle « livreur » limité aux bons et aux commandes. La restauration d'une sauvegarde Ekylibre reprend les livraisons. — *has_deliveries, modules L1 à L5 (claudedocs/design_livraisons.md), 4 migrations (PR #6 et #8).*

### Améliorations

- Exercices — les changements de TVA d'un exercice ouvert (assujettissement, exigibilité des services, rythme de déclaration) passent par un bouton « TVA » et son menu, au lieu d'une rangée de boutons ; l'état reste affiché dans la colonne TVA. — *features/fiscal-years/VatMenu (menu Mantine, nom accessible « TVA, exercice … ») ; une seule action PATCH /fiscal-years/<id>.*
- [Exploitations agricoles] Création d'une exploitation par l'API — le SIREN et le régime de TVA peuvent être fournis d'emblée ; à défaut, ils restent à saisir dans Configuration › Structure. Avec un régime de TVA, le premier exercice est déclaré soumis et, en partie double, prend le rythme de déclaration du régime (CA12A, CA3 trimestrielle ou mensuelle). — *agri_setup.parse et initialize (champs facultatifs siren et vat_regime, validés comme dans organization et tax_profile ; FiscalYear.vat_liable et vat_period d'après agri_setup.VAT_PERIODS) ; meta() expose vat_regimes.*
- Relevés de compte — un relevé se dépose pour tout mois passé, que l'exercice soit ouvert, clôturé ou antérieur au premier exercice, et plusieurs PDF se déposent d'un coup, le mois lu dans le nom du fichier. Sur un exercice clôturé, un relevé ne se remplace pas : on le retire d'abord, avec un motif, puis on dépose le nouveau. Un compte Qonto accepte les relevés déposés à la main pour les mois antérieurs à son premier relevé Qonto ; la synchronisation ne remplace jamais un relevé déposé et signale l'écart. — *bank_statements.upload_window, qonto_start, closed_fiscal_year, remove ; index unique partiel uq_bank_statements_active (migration c4d6e8f0a2b4) ; POST /api/v1/bank-accounts/<id>/statements/<sid>/remove ; upload_months remplacé par upload (issue #3, PR #28).*
- [Exploitations agricoles] Micro-BA tenu en partie double — à la création d'une exploitation au micro-BA, la tenue se choisit (simplifiée par défaut, ou partie double). En partie double, le résultat fiscal et la liasse 2139 s'affichent en simulation « si vous étiez au réel », à ne pas déposer, à côté du bénéfice forfaitaire ; le récapitulatif micro-BA reste disponible. — *agri_setup.FarmProfile.micro_bookkeeping, tax_profile.is_micro_ba ; liasse SIMULATION_NOTICE, tax_result micro_ba ; exercice calendaire selon le régime et non la tenue (issue #2, PR #25).*
- Balance — les comptes sont triés dans l'ordre du plan (703 après 40109), avec des sous-totaux par classe et par compte à 3 chiffres, un total général et une alerte si la balance est déséquilibrée. — *services/balance.py, paramètres sort et subtotals de /reports/balance (lot A, PR #15).*
- Restauration d'une sauvegarde Ekylibre — l'écart d'arrondi des à-nouveaux va au report à nouveau, une écriture (de clôture par exemple) peut être exclue des à-nouveaux, et les reports d'Ekylibre au premier jour d'un exercice tiennent lieu d'ouverture au lieu d'être comptés deux fois. — *ekylibre/checks.is_opening (RG, REPO, intitulé « nouveau »), opening.compute depuis last_report (PR #6 et #21).*

### Corrections

- Documents — un relevé de compte remplacé disparaissait de la liste des documents ; il y figure de nouveau. — *documents._bank_statements filtre removed_at au lieu de replaced_at (PR #28).*
- Restauration d'une sauvegarde Ekylibre — une immobilisation dont le compte n'avait aucun mouvement dans la période faisait échouer l'import ; son compte est maintenant repris. — *report.plan ajoute le compte de chaque fiche d'immobilisation (PR #13).*
- [Exploitations agricoles] Compte de résultat agricole — les transferts de charges (comptes 79) figurent dans les reprises et transferts de charges ; le résultat du compte de résultat est de nouveau celui du bilan. — *ligne « Reprises… transferts de charges » ; test de couverture des classes 6 et 7 par référentiel (PR #21).*
- Factures Factur-X — une quantité ronde (7 280 par exemple) s'écrivait en notation scientifique, refusée par le schéma. — *BT-129 sans exposant (PR #7).*
- Exports tableur — un nom de feuille contenant « / » (« Rapprochement au 31/12/2025 ») faisait échouer l'export Excel. — *noms de feuille nettoyés des caractères interdits par Excel (PR #23).*

## 2026.11.6 — Comptabilité agricole et sociétés (18/11/2026)

### ⚠️ Action requise

- Accès API et MCP — APP_BASE_URL doit être l'adresse publique HTTPS (elle donne l'adresse du serveur MCP) et le proxy doit transmettre l'en-tête Authorization vers /mcp et /api/v1.

### Nouveautés

- Facturation électronique — l'écran e-reporting indique la date à laquelle l'émission et l'e-reporting deviennent obligatoires pour l'entreprise : 1er septembre 2026 pour une grande entreprise ou une ETI, 1er septembre 2027 pour une PME ou une micro-entreprise (taille à déclarer dans Structure › Fiscalité, PME par défaut). — *data/regulatory/einvoice.json (einvoice.reception_start, issue_start.large, issue_start.sme) ; tax_profile.KINDS company_size ; ereporting.obligation.*
- Accès API et serveur MCP — Configuration › Accès API crée des clés par usage (par exemple « Aiffel — saisie terrain »), rattachées à un membre de la structure et jamais plus puissantes que son rôle, avec les domaines lus ou écrits (comptabilité, banque, achats, ventes, tiers, TVA et fiscal, immobilisations, agronomie, échéancier, documents), une expiration et des limites ; la clé n'est affichée qu'une fois. Un agent (Aiffel) se branche sur le serveur MCP de Lyvre pour répondre aux questions sur le dossier et saisir des factures d'achat et des dépenses en brouillon, avec la photo du bon ; rien n'est comptabilisé avant « Marquer vérifiée ». Badge du nom de la clé, saisies à vérifier dans « À traiter », journal des appels, « Mes clés d'API » et page d'aide. — *app/api_auth.py (Bearer avant CSRF et tenant), app/mcp_server.py (POST /mcp, JSON-RPC sans état), app/services/api_keys.py, api_domains.py, agent_tools.py, agent_writes.py, agent_review.py, api_journal.py ; table api_keys (méta-base, seed_meta.py), migration a2c4e6f8b1d3 (api_calls, origin_*, external_ref, checked_*) ; doc/api_mcp.md (lots AK1 à AK4).*
- Intégration SUPER PDP (plateforme agréée de facturation électronique) — transmission des factures et avoirs de vente au PDF Factur-X avec leur statut, réception des factures d'achat en tâche de fond ; une seule plateforme agréée à la fois, SUPER PDP et l'émission des ventes par Qonto ne peuvent pas être actives ensemble. — *app/services/superpdp_client.py, superpdp.py, external_config.PDP_ROLES, migration f1a3c5e7b9d2, POST /api/v1/sales/<id>/superpdp, POST /api/v1/superpdp/sync (lot PDP1, claudedocs/design_superpdp.md).*
- Imports › Sauvegarde Ekylibre — restauration d'une sauvegarde Ekylibre dans une structure vide, depuis l'application : analyse à blanc avec rapport, puis import tout-ou-rien en tâche de fond (exercices et à-nouveaux calculés, écritures, TVA, tiers, pièces de la période, emprunts, TVA étrangère ; pour une exploitation, activités, surfaces, dernier inventaire et reclassement des comptes de stock). — *app/services/ekylibre/ (profils, restore.py), /api/v1/imports/ekylibre (lots RE1 à RE6).*
- [Exploitations agricoles] Outils › Calculettes — amortissement, acomptes de TVA, micro-BA ou réel, plafond DEP, révision des fermages, cotisations MSA, marge brute, coût du matériel, remboursement forfaitaire, les 34 outils de la calculette de l'exploitation (mesures, débit de chantier, semis, fertilisation, pulvérisation, récolte, élevage…), Certiphyto, DUER, TO-DE, aides PAC, sous-activité, et une carte (parcelles PAC, zone vulnérable, Natura 2000, zone défavorisée) ; paramètres datés et sourcés, préremplissage depuis le dossier, rien n'est enregistré. — *app/services/calculators/, data/regulatory/tools.json, data/agri_less_favoured_areas.json (lots AG12.a à AG12.e, CG5.e, CG6).*
- [Exploitations agricoles] Facture électronique agricole — autofactures reçues (Factur-X, CII, UBL) enregistrées en ventes, acceptées, contestées ou refusées ; décomptes de coopérative passés en une écriture ; mention B2C et e-reporting des ventes directes sans facture ; reprise d'un FEC au plan agricole de 1986 et d'un fichier Isacompta avec ses sections analytiques. — *lots AG10.a à AG10.e (Ventes › Autofactures reçues, Ventes › Décomptes de coopérative, export B2C).*
- [Exploitations agricoles] Listes de contrôle dans l'échéancier — clôture, campagne PAC, mois fiscal de mai et automne, avec un lien vers chaque écran et des étapes cochées d'après le dossier (relevés rapprochés, inventaire, écriture de stock…). — *app/services/checklists.py, data/checklists/checklists.yml, table checklist_marks (migration d4e6f8a0b2c4), /api/v1/checklists (lot AG9b.e).*
- [Exploitations agricoles] Assistant Claude (intégration à activer) — questions sur le dossier depuis l'en-tête, réponse au fil de l'eau, lecture de l'échéancier, des comptes, de la TVA, du résultat fiscal, de la MSA, des marges, des aides et des contrôles de clôture, réponses sourcées par les fiches d'échéances et les paramètres datés ; brouillons à ouvrir (écriture, appel MSA, échéance, écran) et boutons « Expliquer » ; usage et coût du mois, Lexicon en option ; aucune écriture passée par l'assistant. — *app/services/assistant/ (settings, prompt, tools, loop), app/api/assistant.py (SSE), tables assistant_* (migration c3d5e7f9a1b3), intégration « assistant » avec clé ANTHROPIC_API_KEY du serveur prioritaire, SDK anthropic 2.x (lots AG9b.a à AG9b.d, jeu d'évaluation tests/assistant_evals + scripts/run_assistant_evals.py, propositions assistant_proposals, corpus en cache app/services/assistant/corpus.py).*
- [Exploitations agricoles] Activités — ateliers et activités de l'exploitation (productions de Lexicon et leurs dates de cycle, qui déterminent la campagne), surfaces et effectifs par campagne ; ventilation des charges et produits sur les activités, directement ou par clé de répartition (surface, effectif), règles par compte et taux de couverture ; champ « Affectation analytique » dans la saisie d'écriture, les achats, les règles bancaires, les opérations, les aides, les immobilisations et l'inventaire ; marges par activité et par atelier (production nette des achats d'animaux, charges opérationnelles du RICA, marge brute par hectare ou par tête), activités auxiliaires réparties, rapprochement avec le résultat comptable, état figé à la clôture, exports XLSX et PDF. — *app/services/analytic.py, tables workshops / activities / campaigns / activity_productions (migration e9f1a3b5c7d9), data/analytic/lexicon_productions.json (scripts/build_lexicon_productions.py), pages /activities/ et /analytic/ (lots AG8.a à AG8.e, migration b2c4d6e8f0a2, analytic_allocation.py, analytic_margins.py, data/analytic/margin_classes.yml, migrations f0a2b4c6d8e0 et a1b3c5d7e9f1).*
- [Exploitations agricoles] Cotisations MSA — assiette sociale de l'exercice par exploitant, du résultat fiscal à l'assiette des cotisations (réintégrations, DJA, abattement de 26 % borné), avec export ; historique des assiettes, comparaison entre moyenne triennale et assiette annuelle, délais d'option et de dénonciation ; registre des appels avec détail de la CSG, paiements rapprochés, mensualités proposées et rappel de modulation ; CSG non déductible reportée au résultat fiscal, charge à payer à la clôture et contrôles ; estimation indicative des cotisations ligne par ligne d'après le barème MSA 2026. — *app/services/msa.py, tables msa_people / msa_bases / msa_adjustments (migration b6c8d0e2f4a6), paramètres data/regulatory/msa.json, /api/v1/fiscal-years/<id>/msa, page /msa/ (lots AG7.a à AG7.e, msa_ventilation.py, msa_estimate.py, migration d8e0f2a4b6c8, assiettes saisies, comparaison, fiche SOC-03, table msa_calls migration c7d9e1f3a5b7).*
- [Exploitations agricoles] Plus-values et crédits d'impôt — plus-values des immobilisations cédées réparties en court et long terme, simulation de l'exonération de l'art. 151 septies (par associé en société) reportée dans le résultat fiscal, et crédits d'impôt bio, HVE et remplacement pour congés calculés et répartis par associé (montants à valider). — *app/services/capital_gains.py, tables capital_gain_choices / tax_credits (migration a5b7c9d1e3f5), paramètres ba.pv.* et ba.credit.*, /api/v1/fiscal-years/<id>/capital-gains et /tax-credits (lot AG6.g).*
- [Exploitations agricoles] Aide à la liasse BA — cases et montants de la 2139 (réel simplifié) ou de la 2143 (réel normal) calculés depuis la comptabilité et le résultat fiscal, avec contrôles d'équilibre, à recopier sur les formulaires ; exports XLSX et PDF. Correspondance comptes → cases à valider par l'expert-comptable. — *app/services/liasse.py, data/liasse/2139_2026.json et 2143_2026.json, /api/v1/fiscal-years/<id>/liasse, /fiscal-years/<id>/liasse.xlsx|pdf (lot AG6.f).*
- [Exploitations agricoles] Régime des bénéfices agricoles — moyenne triennale des recettes (façon × 3, GAEC) et alerte de changement de régime, simulation micro-BA ou réel, contrôle des revenus accessoires (50 % et 100 000 €, alerte d'IS de plein droit en société civile), réintégration des créances au passage au réel (72 E bis), étalement des revenus exceptionnels par septièmes (75-0 A) et historique des bénéfices pour la moyenne triennale (75-0 B). — *app/services/ba_regimes.py, tables ba_history_years / income_spreads, accounts.ba_income_class (migration f4a6b8c0d2e4), paramètres ba.spread.*, /api/v1/fiscal-years/<id>/ba-regime et /income-spreads (lot AG6.e).*
- [Exploitations agricoles] Provision 73 A des vaches — hausse de valeur des vaches laitières et allaitantes proposée par catégorie (sans compensation), plafonnée par exploitant et minorée sans contrat pluriannuel, écriture de dotation et de reprises (sorties, 6e exercice avec exonération définitive dans le résultat fiscal) et registre par exercice d'origine. — *app/services/cow_provision.py, tables cow_provisions / cow_provision_releases, stock_lines.cow_category, fiscal_years.egalim_contract (migration e3f5a7b9c1d2), paramètres ba.cow.*, source COW_PROVISION (lot AG6.d).*
- [Exploitations agricoles] DEP — plafond calculé sur le bénéfice après l'abattement JA, déduction de l'exercice dans le résultat fiscal, registre des déductions (et anciennes DPI/DPA) avec utilisations, aléas et réintégration au 10e exercice, épargne suivie sur le compte bancaire repéré et ses substituts, et valeur ajoutée pour l'aléa économique. — *app/services/dep.py, tables dep_entries / dep_movements / dep_substitutes, bank_accounts.dep_savings (migration d2e4f6a8b0c1), paramètres ba.dep.*, /api/v1/fiscal-years/<id>/dep (lot AG6.c).*
- [Exploitations agricoles] Abattement jeune agriculteur — calculé dans le résultat fiscal pendant les 60 mois suivant l'installation aidée (75 %, ou 50 % et 30 % par tranches ; 100 % puis 60 % et au moins la DJA l'exercice de son inscription), pour l'exploitant individuel ou l'associé exploitant JA. — *app/services/young_farmer.py, paramètres ba.ja.* (lot AG6.b).*
- [Exploitations agricoles] Résultat fiscal — passage du résultat comptable au résultat fiscal des bénéfices agricoles, avec l'écart de valeur fiscale des stocks et l'abattage sanitaire proposés, la CSG non déductible et les retraitements saisis, puis la répartition par associé (pleine propriété et usufruit, ou droits aux bénéfices des statuts) ; export XLSX. — *app/services/tax_result.py, tables tax_results / tax_result_lines, associates.is_operator / young_farmer_since / profit_share_bp (migration c1d3e5f7a9b0), /api/v1/fiscal-years/<id>/tax-result (lot AG6.a).*
- [Exploitations agricoles] Mort, sinistre et abattage sanitaire des biens vivants — la sortie d'un animal ou d'un lot passe sa valeur nette en 6571 et l'indemnité en 7571 ; l'abattage sanitaire ouvre un registre de reconstitution du cheptel sur 2 ans, rappelé dans l'échéancier ; les biens vivants se déprécient à la clôture (294). — *app/services/living_exits.py, tables asset_living_exits / living_reinvestments / asset_impairments (migration b0c2d4e6f8a9), source LIVING_IMPAIRMENT, fiche DIV-06, /api/v1/assets/<id>/living-exits (lot AG5.c).*
- [Exploitations agricoles] Biens vivants en cours et entrées en production — à la clôture, les coûts de croissance des animaux et plantations pas encore en production passent en en-cours (234 / 7222), puis la mise en service les vire en 24 ; un animal du stock qui devient reproducteur entre dans les immobilisations depuis son lot (24 / 724). — *app/services/living_assets.py, table living_wip_costs, stock_lot_movements.asset_id (migration a9b1c3d5e7f8), source LIVING_WIP, /api/v1/fiscal-years/<id>/closing/living-wip, POST /api/v1/stock-lots/<id>/to-fixed-assets (lot AG5.b).*
- [Exploitations agricoles] Biens vivants immobilisés — reproducteurs, animaux de service et plantations ont leur nature, espèce, catégorie d'âge et effectif ; un lot se sort en partie au coût moyen, et la cession d'un bien vivant passe en 6571 / 7571. — *colonnes assets.living_kind / species / age_class / units / origin (migration f8a0b2c4d6e7), assets.split_living, POST /api/v1/assets/<id>/living-exit, GET /api/v1/assets?living=1 (lot AG5.a).*
- [Exploitations agricoles] Valeur fiscale des stocks — à côté de la valeur comptable, chaque ligne d'inventaire peut prendre la méthode forfaitaire (20 %, 30 % pour les bovins et la viticulture), le stock bloqué de l'art. 72 B bis ou une valeur saisie ; l'écart avec la comptabilité est calculé pour le tableau de passage fiscal et figure dans l'export. — *app/services/stock_tax.py, colonnes stock_lines.fiscal_* (migration e7f9a1b3c5d6), contrôles stock_fiscal (lot AG4.e).*
- [Exploitations agricoles] Écriture de stock à la clôture — depuis l'inventaire, Lyvre annule le stock initial et constate le stock final compte par compte, avec les dépréciations, sans extourne à l'ouverture ; la clôture signale un inventaire oublié ou modifié depuis l'écriture, et l'état d'inventaire s'exporte en XLSX. — *app/services/stock_entry.py, source STOCK, POST/DELETE /api/v1/fiscal-years/<id>/stock/entry, /fiscal-years/<id>/stock.xlsx, contrôles stock_* (lot AG4.d).*
- [Exploitations agricoles] Avances aux cultures — une fiche par culture en terre à la clôture, valorisée au coût standard de vos barèmes par hectare et par mois (variantes F, M1, M2) ou au coût réel des charges de l'art. 72 A cochées avec leur quote-part ; elle alimente sa ligne d'inventaire. — *app/services/crop_advances.py, tables crop_standards / crop_standard_rows / crop_advances / crop_advance_costs (migration d6e8f0a2b4c5), /api/v1/crop-advances, /api/v1/crop-standards (lot AG4.c).*
- [Exploitations agricoles] Lots d'animaux — à l'inventaire, chaque lot (espèce, catégorie d'âge, destination) suit ses naissances, achats, ventes, morts et passages d'un lot à l'autre ; Lyvre en déduit l'effectif théorique et signale l'écart avec l'effectif compté. — *app/services/stock_lots.py, tables stock_lots / stock_lot_movements, colonnes stock_lines.lot_id / heads / gap_reason (migration c5d7e9f1a3b4), /api/v1/stock-lots (lot AG4.b).*
- [Exploitations agricoles] Inventaire de clôture — les stocks de l'exercice ligne par ligne (approvisionnements, animaux, végétaux en terre, en-cours et produits), valorisés au coût réel, au coût standard, au prix de détail moins une décote par catégorie ou à la méthode forfaitaire, avec les feuilles de comptage, la reprise de l'exercice précédent et l'import d'un tableur. — *data/agri_stock_accounts.yml, data/agri_price_references.yml, data/regulatory/stock.json, app/services/stock_inventory.py, tables stock_* (migration b4c6d8e0f2a3), /api/v1/fiscal-years/<id>/stock, /api/v1/stock-standards (lot AG4.a).*
- [Exploitations agricoles] Montants PAC publiés — l'écran des aides compare, pour une année, les aides publiées par l'ASP pour votre SIREN (FEAGA, FEADER) aux versements rattachés et aux comptes de subventions, à titre d'information. — *app/services/lexicon.py (GET /links/enterprises/<siren>.json, LEXICON_API_KEY), app/services/aid_cap.py, table cap_published (migration a3b5c7d9e1f2), GET/POST /api/v1/aids/cap-check (lot AG3.e).*
- [Exploitations agricoles] Subventions d'investissement — octroi en 441 / 131 à la décision, immobilisations financées par la subvention, reprise en 139 / 747 calculée à la clôture au rythme de leur amortissement (le reste à leur cession), reprise saisie pour un terrain, et tableau des subventions pour l'annexe ; la DJA suit ces règles pour sa part d'investissement. — *app/services/aid_grants.py, aids.grant_entry_id, tables aid_assets et aid_releases (migration f2a4b6c8d0e1), sources AID_GRANT / AID_RELEASE, /api/v1/aids/<id>/grant|assets, /api/v1/fiscal-years/<id>/closing/aid-releases (lot AG3.d).*
- [Exploitations agricoles] Aides à la clôture — à l'inventaire, Lyvre propose pour chaque dossier l'aide acquise et non encore versée (produit à recevoir, 441) ou versée d'avance (487), extournée à l'ouverture ; la clôture signale celles qui manquent, et l'échéancier rappelle la date limite de demande de paiement de chaque dossier. — *app/services/aid_closing.py, table aid_accruals (migration e1f3a5b7c9d0), /api/v1/fiscal-years/<id>/closing/aids, règle lyvre « aids » de la fiche PAC-07 (lot AG3.c).*
- [Exploitations agricoles] Virements d'aides rapprochés — dans les transactions, un virement de l'ASP, de FranceAgriMer ou de la Région se rattache à un ou plusieurs dossiers d'aide, ventilé et, s'il n'est pas encore comptabilisé, passé sur les comptes des dossiers ; la clôture signale les virements d'aides non rattachés. — *data/aids/payers.yml, app/services/aid_payments.py, GET /api/v1/aids/candidates, POST /api/v1/aids/link, contrôle de clôture aid_unlinked (lot AG3.b).*
- [Exploitations agricoles] Aides et subventions — un registre des dossiers d'aide par campagne (PAC, ICHN, MAEC, DJA, aides régionales, investissements) avec les montants demandés, notifiés et versés, le reste à percevoir et le compte proposé ; la campagne PAC se crée en une fois d'après le profil de l'exploitation. — *data/aids/schemes.yml, app/services/aids.py, tables aids et aid_payments (migration d0e2f4a6b8c9), /api/v1/aids (lot AG3.a).*
- [Exploitations agricoles] Échéancier dans votre agenda — une adresse iCal personnelle (Google Agenda, Outlook, Calendrier d'Apple) affiche les échéances de l'exploitation et se met à jour d'elle-même ; elle se régénère ou se révoque. — *app/services/agenda_ical.py (RFC 5545), /agenda/ical/<instance>/<jeton>.ics, GET/POST/DELETE /api/v1/agenda/ical (lot AG9a.e).*
- [Exploitations agricoles] Résumé du lundi de l'échéancier — en tête du tableau de bord, en notification et par e-mail aux administrateurs et trésoriers (en retard, cette semaine, à préparer, à vérifier), avec un lien de désabonnement ; l'abonnement se règle dans l'échéancier. — *app/services/agenda_summary.py, table agenda_subscriptions (migration c9d1f3b5e7a8), commande flask agenda send-weekly (timer systemd, doc/agenda.md), GET /api/v1/agenda/summary, GET/PUT /api/v1/agenda/subscription, /agenda/unsubscribe (lot AG9a.d).*
- [Exploitations agricoles] Échéancier — les prélèvements DGFiP et MSA reconnus sur les relevés cochent l'échéance payée (paiement détachable, ou rattaché à la main), et un bloc « À vérifier » signale le passage au RSA ou au réel, un crédit de TVA remboursable, une option à dénoncer, des attestations RFA manquantes, des relevés non rapprochés, le Certiphyto, la fin du plan JA et l'avis de fermage. — *data/deadlines/payees.yml, événements payment, agenda.match_payments, état unlinked, GET /api/v1/agenda/candidates, app/services/agenda_checks.py (lot AG9a.c).*
- [Exploitations agricoles] Compta › Échéancier — déclarations, paiements et démarches de l'exploitation en liste (en retard, cette semaine, à préparer, à venir) ou en calendrier, avec la fiche de chaque échéance (organisme, pièces, pénalités, lien officiel), le montant calculé par Lyvre pour la TVA, et « faite » ou « ignorée ». — *app/services/agenda.py, table deadline_states (migration b8c0e2a4f6d7), GET /api/v1/agenda, page /agenda/.*
- [Exploitations agricoles] Structure › Activités et démarches — profil des démarches de l'exploitation (PAC, caisse MSA, employeur, productions, phyto, irrigation, zone vulnérable, JA, baux ruraux) qui prépare l'échéancier. — *organization.agri_profile (migration a7b9d1f3e5c6), base d'échéances data/deadlines/*.yml (38 fiches), app/services/deadlines.py, data/regulatory/agenda.json, GET /api/v1/deadlines.*
- [Exploitations agricoles] Compta › Remboursement forfaitaire — demande 3520 des exploitations au remboursement forfaitaire agricole calculée depuis les ventes de l'année (taux de 5,59 % et 4,43 % par compte de vente, clients assujettis), avec les attestations d'achats à joindre, le seuil de 46 000 €, le dépôt et la créance de remboursement ; état récapitulatif PDF et XLSX. — *app/services/rfa.py, tables rfa_attestations et rfa_claims, rfa_rate des catégories et produits, rfa_buyer des tiers (migration f6a8c0e2d4b5), écriture 44583 / 741 en partie double.*
- [Exploitations agricoles] Compta › Déclarations de TVA › Livres — livre des ventes (par catégorie et par taux) et livre des achats (y compris les achats sans TVA déductible, immobilisations à part), contrôlés avec la CA12A de l'année ; exports XLSX et PDF. — *app/services/vat_books.py, GET /api/v1/vat-books/sales|purchases, /vat-books/<kind>.xlsx|.pdf, page /vat-returns/books ; contrôle ventes = lignes 01 à 09, déductible = 17 + 18 − 14.*
- [Exploitations agricoles] Compta › Déclarations de TVA — acomptes trimestriels du régime simplifié agricole (bulletin 3525 bis) aux 5 mai, 5 août, 5 novembre et 5 février ; acompte calculé (1/5 de la TVA due l'année précédente), dispense sous 1 000 €, modulation motivée avec alerte au-delà de 30 %, écriture 44581 / 44551 et imputation sur la CA12A. — *app/services/vat_installments.py, déclarations ACOMPTE, fiscal_years.vat_reference_cents / vat_reference_assets_cents (migration e5f7b9d1c3a4), paramètres vat.rsa.installment_calendar et installment_tolerance_bp.*
- [Exploitations agricoles] Compta › Déclarations de TVA — déclaration annuelle du régime simplifié agricole (CA12A, ou CA12AE sur l'exercice) préparée depuis la comptabilité, dans l'ordre du formulaire 3517-AGR-SD 2026 avec ses codes de case ; crédit antérieur, acomptes versés, remboursement du cadre VII ; échéance au 2e jour ouvré après le 1er mai. — *fiscal_years.vat_period annual, data/ca12a/2026.json, vat_return.form_spec(année, formulaire), clés AAAA-A / AAAA-MM-A, option rsa_fiscal_year, 44581 / 44583 dans la liquidation.*
- Compta › Déclarations de TVA — déclaration trimestrielle (CA3 du régime simplifié agricole sur option), échéance le 5 du deuxième mois après le trimestre ; demande de remboursement du crédit de TVA (formulaire 3519, à partir de 760 € en cours d'année, de 150 € sur la dernière période) portée case 26. — *fiscal_years.vat_period quarterly, clés AAAA-Tn, vat_returns.refund_cents (migration d4e6a8c0b2f3), débit 44583, app/services/fr_calendar.py (jours ouvrés).*
- [Exploitations agricoles] Nouveau plan « Exploitation agricole » (EI, EARL, GAEC, SCEA…) — plan comptable agricole du Recueil PCG 2026 (titre 5), création de l'instance en trois blocs (forme, impôt et régime des bénéfices agricoles, premier exercice), micro-BA en recettes et dépenses, réel simplifié et réel normal en partie double. — *Instance.chart « agri », data/plan_comptable_agri.json (scripts/build_agri_chart.py), data/agri_pcga1986_map.json, app/services/agri_setup.py, agri_chart.py.*
- [Exploitations agricoles] Compta — bilan et compte de résultat agricoles (biens vivants, avances aux cultures, production autoconsommée, cessions de biens vivants), soldes intermédiaires de gestion et annexe des biens vivants ; export tableur. — *reports.BILAN_LAYOUTS agri / agri_ei, AGRI_CDR_SECTIONS, app/services/agri_reports.py, /api/v1/reports/sig, /api/v1/reports/living-assets, /reports/agri-statements.xlsx.*
- [Exploitations agricoles] États simplifiés — livre des recettes du micro-BA (petites ventes regroupées par jour, recettes exclues repérées) et récapitulatif des recettes sur trois ans avec le bénéfice forfaitaire ; recettes des années antérieures saisissables. — *app/services/micro_ba.py, micro_receipts_years (migration c3d5f7a9b1e2), /api/v1/simple/reports/receipts-book, /micro-ba, /micro-ba/carryover.*
- [Exploitations agricoles] Clôture — conventions d'entraide (472) soldées en 412 ou 402, cotisations MSA à payer en 4311, contrôles propres aux exploitations (472 non soldé, cession d'un bien vivant hors 7571 / 6571, biens vivants sans fiche au registre). — *closing.INVENTORY_KINDS compensation_debit / compensation_credit, closing._agri_checks.*
- [Exploitations agricoles] Catalogue — « Ajouter les articles agricoles » (engrais, semences, aliments, animaux, produits…) avec compte et taux de TVA proposés ; règles bancaires MSA, ASP, FranceAgriMer et fermage ; alerte quand le taux d'une vente diffère de celui de l'article. — *data/agri_purchase_categories.json (scripts/build_agri_categories.py, Lexicon CC-BY-SA), app/services/agri_catalog.py, data/rules_agri.yml.*
- Configuration › Structure — onglet « Fiscalité » (sauf associations) — forme juridique (proposée par Sirene), régimes datés (impôt, bénéfices agricoles, TVA) et options fiscales avec la date limite de renonciation. — *tax_profiles, tax_options, organization.legal_form_code / created_on (migration b2c4e6a8f0d1), app/services/tax_profile.py.*
- Administration › Paramètres réglementaires — seuils, taux et dates datés et sourcés, avec leur fiabilité ; surcharge datée par l'administrateur de la plateforme. — *data/regulatory/*.json, regulatory_values (méta-base), app/services/reg_params.py, /api/v1/regulatory-values.*

### Améliorations

- Décomptes de coopérative — un dossier tenu avec un journal par coopérative (KA, KB… repris d'un FEC) passe ses décomptes dans ce journal, proposé d'après les écritures de la coopérative. La liste des coopératives les présente d'abord, puis les clients et les autres tiers, sans les associés. — *coop_statements.journal_id (migration e6a8c0d2f4b7), suggested_journals, _journal ; form-options entities (group, journal) et journals ; CoopForm.*
- Bilan — l'actif détaille chaque ligne d'immobilisations en brut, amortissements et dépréciations, et net (comme la liasse) ; la ligne globale des amortissements ne garde que ce qui ne se rapproche d'aucune ligne. — *reports._build_bilan_side : gross / depreciation par ligne de classe 2 (213 → 2813, 2913), ligne 28 / 29 « unallocated » ; StatementTable (colonnes Brut, Amort. et dépréc.), BilanPage (actif plus large).*
- Immobilisations — encart « Immobilisations comptabilisées sans fiche » : par compte, brut du grand livre et du registre, écart et amortissements du grand livre ; « Créer la fiche » ouvre une fiche de reprise préremplie (valeur d'origine, cumul amorti des à-nouveaux), sans écriture. Les comptes amortissables sans aucun amortissement (biens vivants immobilisés, bâtiments, matériel) sont signalés. — *assets.ledger_gaps, GET /api/v1/assets/ledger-gaps ; LedgerGapsCard, AssetForm (draft).*
- Aides et subventions — une écriture d'aide globale (aide de base, paiement redistributif, écorégime…) se ventile entre plusieurs dossiers : on en rattache une part, le reste demeure dans « Aides comptabilisées sans dossier ». — *aid_payments.journal_line_id non unique (migration c4e6a8b0d2f5), montants par ligne (amounts) à la création et au rattachement, reste par ligne (total_cents).*
- Régime des bénéfices agricoles (exercice décalé) — la moyenne triennale des recettes porte sur les exercices clos au cours de chacune des trois années, et non plus sur les années civiles ; un exercice de moins de 12 mois dans la moyenne est signalé. — *ba_regimes.year_receipts(by_fiscal_year), _closed_in ; période affichée par année (BaRegimePanel).*
- Inventaire de clôture — « Partir des stocks initiaux » pour un premier inventaire dans Lyvre (reprise d'historique) : une ligne par compte de stock ouvert, quantité et valeur à saisir, stock initial rappelé en note ; confirmation avant de passer une écriture de stock dont le stock final est nul ou inférieur à la moitié du stock initial ; stock initial porté par un compte de regroupement signalé. — *stock_inventory.copy_opening / opening_balances (grouping), POST /api/v1/fiscal-years/<id>/stock/copy-opening, StockEntryBar (ConfirmButton), notes des lignes affichées.*
- Aides et subventions — encart « Aides comptabilisées sans dossier » : les écritures d'aides de l'année (comptes 74 hors 741 et 747) qu'aucun dossier ne couvre, par exemple après la reprise d'un FEC ; on les coche pour créer le dossier (dispositif proposé d'après le compte, soldé, montant notifié présumé égal aux versements) ou pour les rattacher à un dossier de la campagne ou de la précédente, sans nouvelle écriture. Campagnes proposées : aussi celles des exercices ; campagne ouverte par défaut : la plus récente avec un dossier ou une écriture d'aide. — *aid_payments.journal_line_id (migration b3d5f7a9c1e4), aids.ledger_lines / link_lines / create_from_ledger / default_campaign, GET /api/v1/aids?campaign=default (ledger, campaign), POST /api/v1/aids/from-ledger, POST /api/v1/aids/<id>/ledger-lines ; LedgerLinesCard ; chemin du SIREN corrigé (aid_cap, lexicon).*
- Déclarations de TVA — des lignes de TVA collectée ou déductible sans code de TVA bloquent désormais la validation (la déclaration aurait été incomplète, par exemple « néant » après la reprise d'un FEC sans codes) ; l'en-tête indique « Déclaration incomplète ». Les lignes de crédit de TVA (44567) sans code restent un simple avertissement. — *vat_return.checks : erreur clé « uncoded » (hors 44567, CREDIT_ACCOUNT), avertissement pour 44567 ; Check.key, VatReturnPage.*
- TVA d'une exploitation — menu « Déclarations de TVA » toujours visible, avec le message adapté au régime de TVA du profil fiscal (non renseigné, remboursement forfaitaire, non assujetti, ou exercice à paramétrer) ; remboursement forfaitaire : motif de non-application en tête (régime de TVA, seuil dépassé) et simulation repliée, solde débiteur d'un compte de ventes signalé, montants au format français, chemin du profil fiscal corrigé. — *vat_return.setup_hint (GET /api/v1/vat-returns : setup), session._features (agri), rfa.compute : applicable, avertissements de comptes débiteurs, _fr ; RfaPage, VatReturnsPage.*
- Structure › Activités et démarches — indices tirés de la comptabilité sous chaque question (aides PAC 742 à 745, salaires 641 et 645, produits phytosanitaires 60113, fermages 6131, DJA du registre des aides, revenus accessoires repérés, ventes d'animaux ou de végétaux sans production cohérente), bouton « Répondre oui » pour une question non renseignée, alerte quand une réponse contredit la comptabilité, et nombre d'échéances qui dépendent de chaque réponse (liste au survol). Aucune réponse n'est remplie à votre place. — *agri_profile.hints() / uses(), GET et PUT /api/v1/agri-profile (hints, uses), AgriActivities.*
- Structure › Fiscalité (exploitations agricoles) — seuils du micro-BA et du réel normal de 2023 à 2025 (91 900 €, puis 120 000 € ; 391 000 €), donc contrôle du régime de plein droit pour les exercices clos avant 2026 ; avertissement quand un seuil n'est pas paramétré ; date de création vide signalée au lieu d'être présumée postérieure à 1997 ; limite de 50 % des revenus accessoires « inconnue » tant que les recettes agricoles manquent ; libellés des recettes retenues clarifiés ; tableau de repérage limité aux comptes mouvementés ou repérés (interrupteur pour tout voir). — *data/regulatory/ba.json (millésimes 2023 et 2024-2025, validés par l'expert-comptable le 09/11/2026), ba_regimes.micro_allowed / regime / accessory (limit_ratio_cents nul, accounts[].used), BaRegimePanel.*
- Tableau de bord — une seule carte « À traiter » (trésorerie négative prévue, factures échues, brouillards anciens, intégrations recommandées) à côté de l'échéancier de la semaine ; le tableau des dernières écritures est retiré. Page À propos mise à jour. — *AttentionCard.tsx, AgendaWeekCard.tsx (lot DB1), AboutPage.tsx.*
- Navigation — menus sur trois niveaux avec une icône par entrée (pictogrammes agricoles pour les exploitations), menu Gestion (projets, budgets, échéancier, activités, marges), sous-menu Coopératives, onglets Écritures / Lettrage et Baux / Indices, page des éditions comptables, SIG pour toutes les structures, barre latérale repliable et consultation des documents. — *app/menu_config.py imbriqué, PageTabs, /reports/, IconTile, Pictogram, page Documents (lots NV1 à NV5).*
- [Exploitations agricoles] Relecture du cabinet CEGARA — échéances du statut de conjoint collaborateur et de la MSA, avances aux cultures au coût réel par méthode et barèmes 2019-2026, DEP (société, intérêts, délai d'épargne), assiette triennale MSA, stocks (méthode forfaitaire, 72 B bis, provision quand le cours est sous le coût, stock d'entrée au réel), plantations, part salariée des barèmes, exonération jeune agriculteur MSA et fiches de méthode de l'assistant. — *lots CG1 à CG6 (claudedocs/fiabilisation_cegara.md).*
- [Exploitations agricoles] Contrôles des biens vivants — un reproducteur laissé en stock est signalé à l'inventaire et à la clôture (sauf option « reproducteurs maintenus en stock » du profil fiscal), et l'annexe du bilan donne les effectifs des biens vivants immobilisés (ouverture, entrées, sorties, clôture). — *option breeders_in_stock, stock_lots.breeder_warning / checks, agri_reports.living_headcount (lot AG5.d).*

### Corrections

- Calculettes — pour un exercice décalé, « Micro-BA ou réel » (et la simulation de Structure › Fiscalité) prend les recettes de l'exercice clos dans chaque année, et non un mois d'une année civile et onze de l'autre. « Cotisations MSA » reprend l'année et l'assiette calculées par l'écran MSA tant que l'historique est vide. Une calculette qui ne trouve rien à reprendre du dossier le dit et indique où créer l'activité, le bien ou le bail. — *ba_regimes.simulation (exercice clos dans l'année, label) ; calculators.msa.prefill (repli sur msa.compute) ; PREFILL_EMPTY et prefill_empty (API) ; CalculatorPage.*
- Assistant — en service, la réponse restait vide sans message : la conversation n'était plus lisible pendant la diffusion. Elle est relue au moment de répondre, et une réponse interrompue est désormais signalée. Les tableaux de l'assistant s'affichent en tableau ; il lit aussi le bloc « À vérifier » de l'échéancier (exercice manquant…) et le signale en premier. — *api/assistant.assistant_ask (relecture dans le flux) ; AssistantDrawer (fin de flux sans événement, MarkdownTable, paragraphes en div) ; tools.get_agenda « checks » ; PageHeader et ChecklistsPanel (pas de bloc dans un p).*
- Échéancier — quand aucun exercice ne couvre la date du jour, « À vérifier » le signale : la CA12A et les acomptes de TVA ne peuvent pas être calculés. Les rappels silencieux passés (acomptes du prélèvement à la source, prélevés automatiquement ; fins de fenêtres d'option) ne s'affichent plus en retard. La date de la facturation électronique suit la taille d'entreprise déclarée. — *agenda_checks._vat_setup (vat_no_fiscal_year) ; agenda.occurrences (quiet passé → done) ; deadlines règle once avec param (TVA-07, einvoice.issue_start.{company_size}).*
- E-reporting B2C — l'écran s'ouvre sur le dernier mois terminé, celui qu'on exporte, et signale quand la période suit la dernière écriture. En partie double, le cadre des catégories explique que les ventes directes sont celles du journal de caisse au lieu d'afficher un bouton sans case à cocher. — *api/ereporting._period (mois précédent), last_entry_date ; EreportingPage lastMonth, DirectSaleCategories.*
- Ventilation analytique — le taux de couverture se calcule sur les montants nets (avoirs et rabais déduits), comme la liste des comptes. Sans activité ni clé, l'écran invite à les créer au lieu d'offrir un choix vide ; le formulaire d'affectation est en tête des lignes du compte. Quand des fiches d'immobilisation donnent la dotation de l'exercice, les dotations reprises d'un FEC (681, 6811x) ne sont plus à ventiler ni comptées deux fois dans les marges par activité. — *analytic_allocation.coverage (net), records_depreciation, replaced_by_records (resolve_all « replaced », unallocated « replaced ») ; analytic_margins._lines et reconciliation ; AnalyticPage.*
- Inventaire de clôture — une ligne à quantité nulle vaut 0 € sans valeur unitaire à saisir. Les marges par activité regroupent les lignes sans valeur en une seule alerte par inventaire. — *stock_inventory.evaluate (quantité nulle) ; analytic_margins._stocks.*
- Cotisations MSA — l'exploitant ou un associé exploitant ne peut plus être déclaré collaborateur d'exploitation ; une fiche déjà ainsi renseignée est signalée et estimée en chef d'exploitation. Les taux s'écrivent à la française (14,87 %), les assiettes forfaitaires en heures de SMIC ; le formulaire d'ajustement est dans le cadre de l'exploitant ; en exercice décalé, les appels s'ouvrent sur l'année civile qui couvre l'essentiel de l'exercice. — *msa.collaborator_conflict, effective_status (estimation, drapeau SOC-06) ; msa_estimate._pct, _int ; MsaPage mainCivilYear.*
- Aide à la liasse 2139 — le compte 212 tenu sans sous-compte (reprise d'un FEC) est repris en constructions, avec son amortissement 2812 ; l'actif ne s'écarte plus du passif. Tout compte de bilan qu'aucune case ne reprend est désormais nommé dans un avertissement, avec son solde. — *2139_2026.json case AJ (212 hors 2125) ; balance_sheet_tables et liasse.uncovered_accounts.*
- Résultat fiscal — l'historique de la moyenne triennale (75-0 B) présente les années dans l'ordre ; en exercice décalé, une année saisie se lit « clos en ». L'exonération 151 septies montre les recettes de chacune des deux années civiles et ne présente plus une seule année comme une moyenne ; quand les recettes connues dépassent déjà le seuil haut, elle conclut à l'absence d'exonération. — *ba_regimes.averaging_history, _year_label ; capital_gains.septies (missing_years, minimum à 0 pour l'année inconnue).*
- Reprise d'un FEC — les à-nouveaux du fichier (journal AN, RAN ou ANO du premier jour, comptes de bilan seulement) sont désormais reconnus comme écritures d'ouverture ; ils ne comptent plus comme des mouvements de l'exercice (annexe des biens vivants, TVA, trésorerie, analytique, stocks…). Les à-nouveaux déjà importés sont requalifiés, sans changer les montants. — *fec_import.is_opening (OPENING_JOURNALS), source OPENING à l'import de l'historique ; migration d5f7b9c1e3a6.*
- Déclarations de TVA (exploitation à exercice décalé, rythme annuel) — la CA12A de l'année civile qui finit après la clôture de l'exercice est due le 2e jour ouvré après le 1er mai (et non le mois suivant) ; les acomptes de l'année civile qui commence avant l'exercice s'affichent de nouveau (erreur « Les acomptes concernent la déclaration annuelle CA12A »). — *vat_return.period_fiscal_year / period_kind / _annual_year_overlapping, deadline(end, kind) ; utilisés par periods, preview, validate, _credit_carried, checks et vat_installments (reference, save_reference).*

## 2026.11.5 — Solde bancaire des comptes (03/11/2026)

### Nouveautés

- Banque › Comptes bancaires — colonne « Solde bancaire » à côté du solde comptable, calculée depuis le solde d'ouverture du relevé et les transactions importées. Un clic sur le solde (ou sur « Solde d'ouverture à saisir ») permet de saisir ce solde d'ouverture et, si rien n'est encore passé au compte de banque, l'écriture d'apport initial contre les fonds propres (102 ou 103 pour une association, 101 pour une société ou une SCI, 108 pour une entreprise individuelle). — *bank_accounts.opening_balance_cents / opening_balance_date / opening_entry_id (migration a7c9e1b3d5f2), app/services/bank_balance.py, GET / PUT /api/v1/bank-accounts/<id>/opening, source BANK_OPENING, OpeningBalanceForm.*

### Corrections

- Connexion — après une mise à jour de l'application, la page ne s'arrête plus sur « La page n'a pas pu s'afficher » (fichier de la page introuvable) ; elle se recharge d'elle-même. — *frontend/src/app/chunkReload.ts, loadWithReload sur les routes paresseuses (un rechargement, garde de 10 s).*

## 2026.11.4 — Correctif : menu des déclarations de TVA (01/11/2026)

### Corrections

- Compta › Déclarations de TVA — le menu réapparaît pour les instances dont un exercice prépare la TVA (il était masqué en production). — *session._vat_prepared lit la base de l'instance (moteur tenant) ; la route de session est sans instance.*

## 2026.11.3 — Correctif : saisie d'une facture d'achat sans fichier (01/11/2026)

### Corrections

- Achats › Nouvelle facture — le lien « Saisir sans fichier » ouvre de nouveau le formulaire vide (il fallait recharger la page). — *PurchaseFormPage, mode « manual » piloté par l'adresse.*

## 2026.11.2 — Factures réglées en plusieurs fois (01/11/2026)

### Nouveautés

- Une facture se règle en plusieurs fois — acomptes, échéancier, virements échelonnés. Sur la fiche d'une facture d'achat ou à l'encaissement d'une vente, on coche une ou plusieurs lignes de relevé (total sélectionné face au restant) ; la fiche d'achat affiche le montant déjà réglé et le restant à régler. — *purchase_settlement.remaining_cents / paid_cents, link_manual(p, ids), POST /purchases/<id>/payments {bank_transaction_ids}, sale_settlement.match_transactions, POST /sales/<id>/match, TransactionPicker.*
- « Rattacher à une facture » dans Banque › Transactions — une ligne de relevé règle (ou encaisse) en tout ou partie une facture d'achat ou de vente déjà saisie, avec le restant après rattachement ; l'écriture est passée et rapprochée. — *GET /bank-transactions/<id>/open-invoices, can_link_invoice dans la liste des transactions, LinkInvoiceModal.*

## 2026.11.1 — Société, déclarations de TVA et relevés de compte (01/11/2026)

### ⚠️ Action requise

- Pour les comptes Qonto : lancer une fois « Synchroniser Qonto » — elle relit toute la période pour reprendre les catégories Qonto des transactions déjà importées et récupère les relevés de compte de l'exercice.

### Nouveautés

- [Sociétés] Nouvelle structure « Société (SAS, SASU) » à la création d'une instance, avec le plan comptable général 2026, le bilan et le compte de résultat présentés comme la liasse 2050 et le statut de jeune entreprise innovante dans la Structure. — *Lot T1 : référentiel societe (data/plan_comptable_societe.json extrait du PCG 2026 par scripts/build_pcg_chart.py), rôles de comptes 657 / 757, organization.jei_since (migration b2d4f6a8c0e1).*
- Codes de TVA sur les écritures (TVA par taux et par compte, base HT), régime TVA des tiers (France, Union européenne, hors UE) avec autoliquidation des achats auprès de fournisseurs étrangers, et factures de vente sans TVA française (autoliquidation, exportation) avec leur mention légale. — *Lot T2 : journal_lines.vat_code / vat_base_cents, entities / purchases / sales.vat_regime (migration c3e5a7b9d1f2), data/vat_codes.json, app/services/vat_codes.py, PUT /entries/<id>/lines/<line_id>/vat, PUT /purchases/<id>/vat-regime.*
- Déclarations de TVA mensuelles (CA3) calculées depuis les écritures — cases du formulaire 2026 avec leur code de saisie, lignes de chaque case, contrôles, écriture de liquidation, crédit reporté d'un mois sur l'autre, PDF et tableur pour TeleDEC, mois verrouillé une fois la déclaration déposée. — *Lot T3 : vat_returns, journal_lines.vat_return_id, fiscal_years.vat_period, organization.vat_due_day (migration d4f6b8c0e2a3), data/ca3/2026.json, app/services/vat_return.py, /api/v1/vat-returns, source VAT_RETURN.*
- Règles de catégorisation proposées depuis un mois, d'après les transactions réglées par une facture ou catégorisées à la main ; création des nouvelles et mise à jour de celles dont le tiers ou le compte a changé. — *app/services/rule_suggestions.py, GET / POST /api/v1/rules/suggestions, Tiers › Règles › « Proposer depuis un mois ».*
- Facture d'achat créée depuis le justificatif d'un paiement Qonto (Banque › Transactions, « Créer la facture ») — pièce téléchargée de Qonto et lue, formulaire prérempli, facture réglée par ce paiement. — *app/services/transaction_invoice.py, POST /api/v1/bank-transactions/<id>/purchase-draft, qonto_client.transaction, attachments.stage_bytes, POST /purchases bank_transaction_id.*
- Factures de vente encaissées depuis le relevé — à l'émission d'une facture, le crédit bancaire unique de même montant l'encaisse ; dans Banque › Transactions, « Encaisser F-… » propose les factures ouvertes de même montant. — *sale_settlement.auto_match_sale (émission), sale_settlement.proposals, champ sale_proposals de /bank-accounts/<id>/transactions.*
- [Sociétés] Déclaration de TVA complétée — importations hors UE (TVA à l'importation autoliquidée, lignes A4, I1 à I5 et 24), achats auprès d'un fournisseur non établi dont vous devez la TVA (ligne B4), TVA des avoirs fournisseurs reversée ligne 15, et mention de la TVA autoliquidée sous les lignes concernées. — *Codes AL_I, AL_I10, AL_I55, AL_I21 (compte 4453) et AL_FR (régime fr_rc), data/ca3/2026.json, vérifié sur doc/ref_compta/3310-ca3-sd_5377.pdf et sa notice.*
- Relevés de compte — récupérés de Qonto (au clic et à chaque synchronisation, remplacés s'ils changent) ou déposés en PDF pour les autres banques, consultables dans Banque › Transactions et jamais supprimés. — *Lots RQ1–RQ3 : table bank_statements (migration e5a7c9d1f3b4), app/services/bank_statements.py, /api/v1/bank-accounts/<id>/statements, /bank-statements/<id>.pdf.*
- Archive de l'exercice pour l'expert-comptable (panneau FEC) — le FEC s'il peut être produit, les relevés de compte et la liste des mois sans relevé. — *Lot RQ4 : /fiscal-years/<id>/accountant-archive.zip, views/fec.fec_content.*

### Améliorations

- Banque › Transactions plus lisible — un feu par ligne (à jour, à traiter, anomalie) avec une légende qui filtre, une icône pour le type d'opération et pour le justificatif, la catégorie Qonto, une action principale et les autres dans le menu « … » ; mêmes feux et icônes dans le rapprochement. — *Lots TX1–TX3 : app/services/bank_lights.py, champs light / light_reasons / lights, paramètre light, colonnes qonto_category (migration f6b8d0e2a4c5), frontend/src/components/bank/.*

### Corrections

- Une facture d'achat saisie se règle aussi par une transaction Qonto que Qonto ne rattache à aucune facture (abonnement Qonto, facture absente du module Factures fournisseurs), automatiquement après la synchronisation.
- [Sociétés] Un bien acheté hors de l'Union européenne n'est plus déclaré comme un achat de services (ligne A3) mais comme une importation.

## 2026.10.19 — Version et nouveautés (26/10/2026)

### Nouveautés

- Numéro de version affiché dans le menu utilisateur et sur la page À propos. — *Lot R1 : data/changelog.yml (source unique), app/version.py, scripts/release.py, CHANGELOG.md généré.*
- Page « Nouveautés » dans le menu utilisateur, signalée par une pastille à chaque nouvelle version. — *Lot R2 : GET /api/v1/changelog, préférence changelog_seen.*

## 2026.10.18 — Brevo (26/10/2026)

### ⚠️ Action requise

- [Associations] Pour utiliser Brevo : autoriser l'adresse IP du serveur dans Brevo › Sécurité, puis activer l'intégration, saisir la clé et choisir la liste.

### Nouveautés

- [Associations] La liste des adhérents se synchronise vers une liste de contacts Brevo : un aperçu sans écriture d'abord, puis la synchronisation. — *Lots B1–B3 : intégration brevo, table brevo_links (migration a1c3e5f7b9d2), tâche brevo_sync.*
- [Associations] Pas de doublon : chaque adhérent est lié une fois à son contact, retrouvé par e-mail la première fois ; les désinscrits ne sont jamais réinscrits.
- [Associations] Rapport de synchronisation : contacts créés, rattachés, mis à jour, retirés de la liste, conflits à traiter.

### Améliorations

- [Associations] Après chaque synchronisation HelloAsso, les adhérents concernés sont renvoyés vers Brevo.
- La page À propos présente les nouveautés récentes.

## 2026.10.17 — Structure et Sirene (25/10/2026)

### ⚠️ Action requise

- Ajouter la variable SIRENE_API_KEY au serveur pour faire apparaître les boutons Sirene.

### Nouveautés

- « Compléter depuis Sirene » remplit la Structure (adresse, forme juridique, activité, n° de TVA) à partir de l'API de l'INSEE. — *Lot G3 : services/sirene.py (quota, cache 24 h), nomenclatures INSEE dans data/insee/.*
- Fiche d'un tiers : recherche dans Sirene par nom, SIREN ou SIRET, avec alerte si le SIREN est déjà celui d'un autre tiers. — *Lot G4.*
- Facture d'achat : « Chercher dans Sirene » retrouve un fournisseur connu ou prépare sa création. — *Lot G4 : new_entity appliqué à la création seulement.*
- Mise à jour groupée des tiers depuis Sirene, avec un écran de revue avant d'appliquer. — *Lot G5 : tâche sirene_refresh.*

### Améliorations

- Les mentions légales (forme juridique, capital, greffe, TVA) se saisissent une seule fois, dans Configuration › Structure, et servent aux factures comme aux baux. — *Lot G2, migration f3b5d7e9a1c4 (reprise depuis Facturation).*
- Les tiers ont un SIREN, tiré du SIRET ou saisi seul, et une activité (code NAF).
- [SCI] Une SCI ne voit plus les fonctions réservées aux associations (reçus fiscaux, adhésions, bénévolat, fonds dédiés) ; ses données éventuelles sont conservées. — *Lot G1 : app/association_only.py.*

### Corrections

- Au démarrage, la base de chaque structure est mise à jour, et non plus seulement celle par défaut. — *scripts/migrate_instances.py lancé par l'entrypoint.*

## 2026.10.16 — Mise en production (25/10/2026)

### Nouveautés

- Lyvre est en service sur son nouveau serveur, avec les données et les réglages d'intégration repris. — *Bascule du 25/10/2026 vers le service Dokploy Lyvre ; l'ancien service est arrêté, ses données conservées.*

### Corrections

- Bilan : les colonnes N-1 et Net N-1 restent visibles.
- Graphiques du tableau de bord : les montants de l'axe vertical ne débordent plus (12,3 k€).
- Démarrage du conteneur : le dossier des données est rendu à l'application, sans manipulation. — *docker/entrypoint.sh : chown puis setpriv.*

## 2026.10.15 — Baux (24/10/2026)

### ⚠️ Action requise

- [SCI] Pour signer les baux en ligne : configurer l'intégration Documenso, cocher les gérants (Associés) et renseigner forme juridique et greffe (Structure).

### Nouveautés

- [SCI] Assistant de bail en trois étapes, enregistré en brouillon : conditions, biens loués (bâtiments, terres) avec leur loyer, récapitulatif. — *Lot L1.*
- [SCI] Modèles de bail par type, texte figé à la validation, retouche et PDF. — *Lot L2.*
- [SCI] Carte du bail : photo aérienne, parcelles cadastrales et bâtiments de l'IGN, zones dessinées. — *Lot L3.*
- [SCI] Signature électronique des baux avec Documenso (auto-hébergé), paraphe sur chaque page. — *Lot L4.*
- [SCI] Révision des loyers sur les indices INSEE (ILC, ILAT, IRL) et l'indice des fermages, avec le courrier au locataire. — *Lot L5.*
- Mot de passe oublié : lien sur la page de connexion, nouveau mot de passe choisi depuis un lien reçu par e-mail.

## 2026.10.14 — Reprise Ekylibre (24/10/2026)

### Nouveautés

- [SCI] Reprise d'une comptabilité Ekylibre dans une nouvelle structure : exercices, écritures, tiers, associés, TVA, lettrage, banque, achats, ventes et immobilisations, après un rapport à blanc. — *Lots K1–K4 : app/services/ekylibre.*

### Améliorations

- Les règles de catégorisation passent par le compte du tiers (pièce puis règlement lettré) au lieu d'imputer directement la banque.

## 2026.10.13 — Fiabilité comptable (24/10/2026)

### Nouveautés

- Validation des écritures par lots : une écriture validée ne se modifie plus, elle se corrige par extourne ; historique de chaque écriture. — *Lot F1, migration b1d3f5a7c9e2.*
- Verrouillage de période par exercice : les pièces reçues après sont datées du premier jour ouvert. — *Lot F2.*
- Lettrage des comptes de tiers, automatique ou au clavier, et à-nouveaux détaillés. — *Lot F3 : comptes par rôle à valider avec l'expert-comptable.*
- Charges et produits constatés d'avance proposés à la clôture. — *Lot F4.*
- Immobilisations : composants, plans linéaire et dégressif, dotations à la clôture, cession. — *Lot F5 : méthodes d'Ekylibre, année de 360 jours.*
- Reprise d'historique depuis un fichier FEC ou un tableur. — *Lot F6.*

## 2026.10.12 — Ventes (23/10/2026)

### Nouveautés

- Factures et avoirs numérotés, PDF Factur-X, écriture au journal des ventes, envoi par e-mail. — *Lots S0–S1.*
- Encaissements rapprochés de la banque, relances des factures échues, chiffres de ventes au tableau de bord. — *Lot S2.*
- Devis, transformés en facture. — *Lot S3.*
- Ventes émises par Qonto en option, avec un périmètre choisi pour l'intégration Qonto. — *Lot S4.*
- Factures récurrentes, baux, avis d'échéance et quittances. — *Lot S5.*
- Abonnements d'achat : échéances attendues, facture et prélèvement rattachés, préavis. — *Lot S6.*

## 2026.10.11 — Intégrations par structure (23/10/2026)

### Améliorations

- Les intégrations proposées dépendent de la structure, et les intégrations recommandées sont suggérées. — *Lots I1–I3.*
- Une intégration désactivée ne laisse rien à l'écran ; une action qui en a besoin propose de l'activer. — *Lot I4.*
- Logos des services et rapport de disponibilité sur la page des intégrations. — *Lot I5.*

## 2026.10.10 — Associés (23/10/2026)

### Nouveautés

- [SCI] Module Associés : registre des parts (souscriptions, cessions, démembrement) et capital à une date. — *Lots A1–A2.*
- [SCI] Comptes courants d'associés : facture payée par un associé, notes de frais, apports et retraits. — *Lot A3.*
- [SCI] Intérêts des comptes courants et proposition d'affectation du résultat à la clôture ; import des associés par fichier CSV. — *Lots A4–A5.*

## 2026.10.9 — Utilisateurs et rôles (23/10/2026)

### Nouveautés

- Comptes et rôles choisis à la création ou à l'import d'une structure ; mot de passe à changer à la première connexion. — *Lots E1–E4.*

### Améliorations

- Lecture des factures d'achat plus fiable (montants cohérents, seconde passe OCR, mémoire du fournisseur) ; produit créé depuis une ligne de facture.
- L'envoi d'une facture saisie vers Qonto devient un choix explicite.

## 2026.10.8 — Comptabilité simplifiée (23/10/2026)

### Nouveautés

- Caisse en espèces et dépôts en banque par virement interne. — *Lot D1.*
- Comptabilité simplifiée : recettes et dépenses par catégorie, sans débit ni crédit, états simplifiés et verrouillage d'exercice. — *Lots D2–D4.*
- Passage de la comptabilité simplifiée à la partie double, sans ressaisie. — *Lot D5.*
- Page publique À propos : fonctionnalités et comparaison avec les autres logiciels.

## 2026.10.7 — Reçus fiscaux (23/10/2026)

### Nouveautés

- [Associations] Reçus fiscaux des dons (particuliers et entreprises), annuels ou par don, avec PDF figés et numérotation continue. — *Lots B1–B2 (obligations associatives).*
- [Associations] Envoi des reçus par e-mail, annulation motivée et réémission, état annuel ; dons en nature. — *Lot B3.*

## 2026.10.6 — Projets et budget (23/10/2026)

### Nouveautés

- Projets ou activités sur les écritures, les achats et les règles, avec ventilation d'une ligne. — *Lot C1.*
- Budget annuel ou mensuel par projet, suivi prévu / réalisé et compte de résultat d'un projet. — *Lots C2–C3.*
- Prévisionnel de trésorerie sur 12 mois avec alerte de solde négatif. — *Lot C4.*
- [Associations] Fonds dédiés rattachés à un projet. — *Lot C5.*

## 2026.10.5 — Obligations comptables (23/10/2026)

### Nouveautés

- Rôles par structure : administrateur, trésorier, expert-comptable en lecture seule. — *Lot A1 (obligations associatives).*
- Identité de la structure, numérotation des écritures et export FEC. — *Lots A2–A3.*
- Assistant de clôture : contrôles, écritures d'inventaire, résultat, clôture provisoire puis définitive, réouverture motivée. — *Lot A4.*
- À-nouveaux, extournes et affectation du résultat. — *Lot A5.*
- [Associations] Fonds dédiés à la clôture (dotation et reprise). — *Lot A6.*

## 2026.10.4 — Nouvelle interface (22/10/2026)

### Nouveautés

- Notifications à la fin des tâches longues (synchronisations, envois), avec une cloche dans l'en-tête.

### Améliorations

- Toute l'application passe à une nouvelle interface : plus rapide, utilisable au clavier, thème sombre, lisible sur mobile. — *Front React + Mantine, phases A–I.*

## 2026.10.3 — Factures d'achat (22/10/2026)

### Nouveautés

- Factures fournisseurs Qonto importées dans les achats, avec un catalogue de produits et la TVA de l'exercice. — *Qonto lot 2a.*
- Comptabilisation en engagement (compte par fournisseur) et règlement depuis les paiements Qonto ou les relevés OFX.
- Saisie d'une facture depuis son fichier : lecture Factur-X, texte du PDF ou photo (OCR), pièce conservée, envoi à Qonto en option. — *Qonto lot 2b.*
- Sauvegardes des structures en .zip avec leurs pièces jointes.

## 2026.10.2 — Banque Qonto (21/10/2026)

### Nouveautés

- Comptes Qonto reliés aux comptes bancaires et transactions synchronisées en arrière-plan. — *Qonto phases A–G.*
- Contreparties bancaires rattachées aux tiers, fournisseurs proposés ; opérations annulées et justificatifs gérés.

### Corrections

- [SCI] Une nouvelle SCI ne reçoit plus les règles de catégorisation propres aux associations.

## 2026.10.1 — Plan SCI et intégrations (20/10/2026)

### Nouveautés

- [SCI] Plan comptable SCI au choix à la création d'une structure, menus, bilan et compte de résultat adaptés.
- Saisie d'écriture et rapprochement bancaire au clavier, avec suggestions.
- Écran des intégrations : activer, configurer et tester chaque service.

### Corrections

- [Associations] Bilan associatif : chaque compte apparaît une seule fois, avec le résultat de l'exercice.

## 2026.06.2 — Visibilité et rapport d'activité (28/06/2026)

### Nouveautés

- [Associations] Indicateurs de visibilité et d'impact.
- [Associations] Rapport d'activité exportable.
- [Associations] Statut d'adhésion écrit dans la fiche Odoo de l'adhérent.

## 2026.06.1 — Relances (25/06/2026)

### Nouveautés

- [Associations] Relance par e-mail des adhérents dont l'adhésion arrive à échéance.

## 2026.05.2 — Plusieurs structures (21/05/2026)

### Nouveautés

- Plusieurs structures dans une même installation, une base par structure, restauration d'une structure.
- Déploiement avec Docker.

### Corrections

- Synchronisation Stancer corrigée ; tableau de bord enrichi.

## 2026.05.1 — Odoo (15/05/2026)

### Améliorations

- Factures clients Odoo et menus revus.

## 2026.04.1 — Première version (28/04/2026)

### Nouveautés

- Plan comptable, journaux, écritures et exercices ; bilan, compte de résultat, balance et grand livre.
- Imports bancaires OFX et caisse Odoo, rapprochement bancaire.
- Versements et paiements Stancer, commandes de caisse Odoo, tableau de bord.

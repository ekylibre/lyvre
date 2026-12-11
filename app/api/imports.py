"""Import d'un relevé OFX : les factures d'achat saisies qu'il paie sont réglées, les factures de vente
qu'il encaisse soldées, puis les règles de catégorisation s'appliquent aux nouvelles transactions,
comme après une synchronisation Qonto (`qonto_sync.sync_bank_account`)."""
from flask import jsonify, request

from app.models import BankAccount
from app.services import purchase_settlement, rules_engine
from app.services.ofx_importer import import_ofx

from . import bp, get_or_404, invalid, notice


@bp.route("/imports/ofx", methods=["POST"])
def imports_ofx():
    """Multipart : `bank_account_id`, `ofx_file` (.ofx / .qfx, OFX 1.x SGML ou 2.x XML)."""
    bank_account_id = request.form.get("bank_account_id", type=int)
    if not bank_account_id:
        raise invalid("Choisissez un compte bancaire.", "bank_account_id")
    ba = get_or_404(BankAccount, bank_account_id, "Compte bancaire introuvable.")
    if ba.kind != "bank":
        raise invalid("Une caisse n'a pas de relevé : saisissez ses mouvements dans Banque › Comptes et caisses, "
                      "bouton Mouvements.", "bank_account_id")
    file = request.files.get("ofx_file")
    if not file or not file.filename:
        raise invalid("Choisissez un fichier OFX.", "ofx_file")
    try:
        result = import_ofx(file.stream, ba.id)
    except Exception as exc:  # noqa: BLE001 — fichier illisible : message à l'écran
        raise invalid(f"Fichier OFX illisible : {exc}", "ofx_file") from None
    notices = [notice(f"{result['imported']} transaction(s) importée(s), {result['duplicates']} doublon(s) ignoré(s).",
                      "warning" if result["errors"] else "success")]
    matching = {"matched": 0, "settled": 0, "errors": []}
    if result["imported"]:
        # Factures d'achat saisies en attente : débit unique de même montant → réglées.
        matching = purchase_settlement.auto_match()
        if matching["matched"]:
            notices.append(notice(f"{matching['matched']} facture(s) d'achat rattachée(s) à leur paiement, "
                                  f"{matching['settled']} règlement(s) passé(s)."))
        notices += [notice(e, "danger") for e in matching["errors"]]
        # Factures de vente : crédit unique de même montant que le restant dû → encaissée.
        from app.services import sale_settlement
        sales = sale_settlement.auto_match()
        if sales["matched"]:
            notices.append(notice(f"{sales['matched']} facture(s) de vente encaissée(s)."))
        notices += [notice(e, "danger") for e in sales["errors"]]
        # Règles de catégorisation, après les règlements (apply_rules ignore les transactions qui paient
        # ou encaissent une facture) : tiers, catégorie et écritures rapprochées.
        rules = rules_engine.apply_rules(result["created"])
        if rules["matched"]:
            notices.append(notice(f"{rules['matched']} transaction(s) catégorisée(s) par les règles, "
                                  f"{rules['posted']} écriture(s) passée(s) et rapprochée(s)."))
        result["errors"] += rules["errors"]
    else:
        rules = {"matched": 0, "posted": 0}
    return jsonify(result={"imported": result["imported"], "duplicates": result["duplicates"],
                           "errors": result["errors"], "matched": matching["matched"],
                           "settled": matching["settled"], "rules_matched": rules["matched"],
                           "rules_posted": rules["posted"]}, notices=notices)

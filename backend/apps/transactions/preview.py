"""Preview of editing an operation: the asset's position before and after, without saving anything.

The change is applied inside a transaction that is always rolled back: no cache is invalidated and no change record
is written. Both cost methods are replayed (portfolio ``cost_basis_method`` and fiscal ``fiscal_cost_method``).
"""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction as db_transaction

from apps.assets.models import Settings
from apps.portfolio.services import QTY_Q, _process_transactions


class _Rollback(Exception):
    pass


def _asset_state(lots, realized_sales, asset, money_exp):
    asset_lots = lots.get(asset.id, ())
    quantity = sum((lot["qty"] for lot in asset_lots), Decimal("0"))
    cost = sum((lot["qty"] * lot["price_per_unit"] for lot in asset_lots), Decimal("0"))
    sales = [s for s in realized_sales if s["asset_name"] == asset.name and s["asset_ticker"] == asset.ticker]
    realized = sum((Decimal(s["realized_pnl"]) for s in sales), Decimal("0"))
    return {
        "quantity": format(quantity.quantize(QTY_Q).normalize(), "f") if quantity else "0",
        "cost": str(cost.quantize(money_exp, rounding=ROUND_HALF_UP)),
        "average_cost": str((cost / quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
        if quantity
        else None,
        "realized_pnl": str(realized.quantize(money_exp, rounding=ROUND_HALF_UP)),
        "sales": {
            s["recorded_at"]: {
                "date": s["date"],
                "quantity": s["quantity"],
                "realized_pnl": s["realized_pnl"],
                "oversell_quantity": s["oversell_quantity"],
            }
            for s in sales
        },
    }


def _positions(user, assets):
    settings = Settings.load(user)
    money_exp = Decimal(10) ** -settings.rounding_money
    methods = {"portfolio": settings.cost_basis_method, "fiscal": settings.fiscal_cost_method}
    result = {}
    for label, method in methods.items():
        lots, realized_sales, _, _ = _process_transactions(user, method=method)
        result[label] = {
            "method": method,
            "assets": {str(a.id): _asset_state(lots, realized_sales, a, money_exp) for a in assets},
        }
    return result


def _compare(before, after, assets):
    """Per asset and method: the state before and after, the sales whose result changes and oversell warnings."""
    out = {}
    warnings = []
    for asset in assets:
        key = str(asset.id)
        entry = {"asset_id": key, "asset_name": asset.name, "methods": {}}
        for label in before:
            b, a = before[label]["assets"][key], after[label]["assets"][key]
            changed_sales = []
            for recorded_at in sorted(
                set(b["sales"]) | set(a["sales"]), key=lambda r: (a["sales"].get(r) or b["sales"][r])["date"]
            ):
                old, new = b["sales"].get(recorded_at), a["sales"].get(recorded_at)
                if old != new:
                    changed_sales.append(
                        {
                            "date": (new or old)["date"],
                            "quantity": (new or old)["quantity"],
                            "realized_pnl_before": old["realized_pnl"] if old else None,
                            "realized_pnl_after": new["realized_pnl"] if new else None,
                        }
                    )
                if (
                    new
                    and Decimal(new["oversell_quantity"]) > 0
                    and not (old and Decimal(old["oversell_quantity"]) > 0)
                ):
                    warnings.append(
                        f"{asset.name}: the sale of {new['date']} would sell {format(Decimal(new['oversell_quantity']).normalize(), 'f')} shares more "
                        f"than were held ({before[label]['method']})."
                    )
            entry["methods"][label] = {
                "method": before[label]["method"],
                "before": {k: v for k, v in b.items() if k != "sales"},
                "after": {k: v for k, v in a.items() if k != "sales"},
                "affected_sales": changed_sales,
            }
        out[key] = entry
    if after["portfolio"]["method"] == after["fiscal"]["method"]:
        for entry in out.values():
            entry["methods"].pop("fiscal")  # same method: the same figures twice
    return list(out.values()), list(dict.fromkeys(warnings))


def preview_transaction_update(user, serializer):
    """Validate ``serializer`` (a partial update of an operation) and return the effect of saving it."""
    instance = serializer.instance
    old_asset = instance.asset
    new_asset = serializer.validated_data.get("asset", old_asset)
    assets = [old_asset] if new_asset.id == old_asset.id else [old_asset, new_asset]

    before = _positions(user, assets)
    after = None
    try:
        with db_transaction.atomic():
            serializer.save()
            after = _positions(user, assets)
            raise _Rollback
    except _Rollback:
        pass
    instance.refresh_from_db()
    positions, warnings = _compare(before, after, assets)
    return {"positions": positions, "warnings": warnings}

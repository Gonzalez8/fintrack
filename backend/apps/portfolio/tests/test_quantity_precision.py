"""Quantities keep up to 8 decimals (1 satoshi = 0.00000001 BTC) end to end.

Stored exactly, computed exactly, returned exactly; the ``rounding_qty`` setting is
display-only (the web applies it), so it never changes a figure here.
"""

import datetime
import json
import re
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.assets.models import Account, Asset, Settings
from apps.portfolio.sale_simulation import simulate_sale
from apps.portfolio.services import calculate_portfolio, calculate_portfolio_full, position_history
from apps.transactions.models import StockSplit, Transaction

User = get_user_model()
D = datetime.date


@pytest.fixture
def user(db):
    u = User.objects.create_user(username="satoshi", password="testpass123")
    Settings.load(u)
    return u


@pytest.fixture
def client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


@pytest.fixture
def account(user):
    return Account.objects.create(owner=user, name="Exchange", type="INVERSION", currency="EUR")


@pytest.fixture
def btc(user):
    return Asset.objects.create(
        owner=user, name="Bitcoin", ticker="BTC-EUR", type="CRYPTO", currency="EUR", current_price=Decimal("80000")
    )


def _create(client, asset, account, type_, date, qty, price):
    return client.post(
        "/api/transactions/",
        {
            "date": date,
            "type": type_,
            "asset": str(asset.id),
            "account": str(account.id),
            "quantity": qty,
            "price": price,
            "commission": "0",
            "tax": "0",
        },
        format="json",
    )


def _two_buys(client, btc, account):
    assert _create(client, btc, account, "BUY", "2026-01-10", "0.0124615", "60000").status_code == 201
    assert _create(client, btc, account, "BUY", "2026-02-10", "0.0014013", "70000").status_code == 201


def _position(user):
    (position,) = calculate_portfolio(user)["positions"]
    return position


class TestStoredExactly:
    def test_two_buys_add_up_exactly(self, client, user, btc, account):
        _two_buys(client, btc, account)

        assert sorted(Transaction.objects.values_list("quantity", flat=True)) == [
            Decimal("0.0014013"),
            Decimal("0.0124615"),
        ]
        position = _position(user)
        assert Decimal(position["quantity"]) == Decimal("0.0138628")
        # cost = 0.0124615 × 60000 + 0.0014013 × 70000 = 747.69 + 98.091
        assert position["cost_basis"] == "845.78"
        # market value from the exact quantity: 0.0138628 × 80000
        assert position["market_value"] == "1109.02"

    def test_api_returns_the_quantity_unrounded(self, client, btc, account):
        res = _create(client, btc, account, "BUY", "2026-01-10", "0.0124615", "60000")
        assert Decimal(res.json()["quantity"]) == Decimal("0.0124615")

    def test_one_satoshi(self, client, btc, account):
        assert _create(client, btc, account, "BUY", "2026-01-10", "0.00000001", "60000").status_code == 201

    def test_nine_decimals_are_rejected(self, client, btc, account):
        res = _create(client, btc, account, "BUY", "2026-01-10", "0.000000001", "60000")
        assert res.status_code == 400
        assert "8 decimal places" in str(res.json()["quantity"])
        assert not Transaction.objects.exists()

    def test_editing_to_eight_decimals(self, client, btc, account):
        tx_id = _create(client, btc, account, "BUY", "2026-01-10", "1", "60000").json()["id"]
        res = client.patch(f"/api/transactions/{tx_id}/", {"quantity": "0.12345678"}, format="json")
        assert res.status_code == 200
        assert Transaction.objects.get(pk=tx_id).quantity == Decimal("0.12345678")


class TestEngine:
    @pytest.mark.parametrize("method", ["FIFO", "LIFO", "WAC"])
    def test_selling_one_satoshi(self, client, user, btc, account, method):
        Settings.objects.filter(user=user).update(cost_basis_method=method, fiscal_cost_method=method)
        _two_buys(client, btc, account)
        assert _create(client, btc, account, "SELL", "2026-03-10", "0.00000001", "80000").status_code == 201

        data = calculate_portfolio_full(user)
        (position,) = data["positions"]
        assert Decimal(position["quantity"]) == Decimal("0.01386279")
        (sale,) = data["realized_sales"]
        assert Decimal(sale["quantity"]) == Decimal("0.00000001")
        assert Decimal(sale["oversell_quantity"]) == 0

    def test_fifo_takes_the_satoshi_from_the_first_lot(self, client, user, btc, account):
        _two_buys(client, btc, account)
        _create(client, btc, account, "SELL", "2026-03-10", "0.00000001", "80000")

        r = simulate_sale(user, btc.id, Decimal("0.0138627"), Decimal("80000"), today=D(2026, 6, 1))
        held = [(Decimal(lot["quantity_held"]), Decimal(lot["quantity_sold"])) for lot in r["lots"]]
        assert held == [
            (Decimal("0.01246149"), Decimal("0.01246149")),
            (Decimal("0.0014013"), Decimal("0.00140121")),
        ]

    def test_split_with_eight_decimals(self, user, btc, account):
        Transaction.objects.create(
            owner=user, asset=btc, account=account, type="BUY", date=D(2026, 1, 10),
            quantity=Decimal("0.12345678"), price=Decimal("100"),
        )  # fmt: skip
        StockSplit.objects.create(
            owner=user, asset=btc, date=D(2026, 2, 1), ratio_from=Decimal("1"), ratio_to=Decimal("4")
        )
        assert Decimal(_position(user)["quantity"]) == Decimal("0.49382712")
        assert Decimal(position_history(user, btc)["quantity"]) == Decimal("0.49382712")

    def test_split_ratio_keeps_eight_decimals(self, user, btc):
        sp = StockSplit.objects.create(
            owner=user, asset=btc, date=D(2026, 2, 1), ratio_from=Decimal("1"), ratio_to=Decimal("1.12345678")
        )
        sp.refresh_from_db()
        assert sp.ratio_to == Decimal("1.12345678")

    def test_partial_sale_simulation(self, client, user, btc, account):
        _two_buys(client, btc, account)
        r = simulate_sale(user, btc.id, Decimal("0.01300001"), Decimal("80000"), today=D(2026, 6, 1))
        sold = sum((Decimal(lot["quantity_sold"]) for lot in r["lots"]), Decimal("0"))
        assert sold == Decimal("0.01300001")
        assert Decimal(r["lots"][1]["quantity_sold"]) == Decimal("0.00053851")


class TestPlainNotation:
    """str(Decimal) writes 1E-8; every quantity in a response must be plain."""

    def test_one_satoshi_everywhere(self, client, user, btc, account):
        _create(client, btc, account, "BUY", "2026-01-10", "0.00000002", "60000")
        _create(client, btc, account, "SELL", "2026-02-10", "0.00000001", "70000")

        data = calculate_portfolio_full(user)
        assert data["positions"][0]["quantity"] == "0.00000001"
        assert data["realized_sales"][0]["quantity"] == "0.00000001"
        history = position_history(user, btc)
        assert history["quantity"] == "0.00000001"
        assert [e["quantity"] for e in history["events"]] == ["0.00000002", "0.00000001"]
        sim = simulate_sale(user, btc.id, Decimal("0.00000001"), today=D(2026, 6, 1))
        assert (sim["quantity"], sim["asset"]["held"]) == ("0.00000001", "0.00000001")
        assert sim["lots"][0]["quantity_sold"] == "0.00000001"
        res = client.get(f"/api/portfolio/simulate-sale/?asset_id={btc.id}&quantity=0.00000001")
        assert not re.search(r"\dE-\d", json.dumps(res.json()))


class TestNonIntegerSplit:
    """A 3:2 split on 1 share leaves 1.5 shares; 2:3 leaves 0.666… that the screen shows as 0.66666667."""

    @pytest.fixture
    def two_thirds(self, user, btc, account):
        Transaction.objects.create(
            owner=user, asset=btc, account=account, type="BUY", date=D(2026, 1, 10),
            quantity=Decimal("1"), price=Decimal("90"),
        )  # fmt: skip
        StockSplit.objects.create(
            owner=user, asset=btc, date=D(2026, 2, 1), ratio_from=Decimal("3"), ratio_to=Decimal("2")
        )

    def test_shown_quantity_sells_the_whole_position(self, user, btc, two_thirds):
        assert _position(user)["quantity"] == "0.66666667"
        sim = simulate_sale(user, btc.id, Decimal("0.66666667"), Decimal("100"), today=D(2026, 6, 1))
        assert sim["quantity"] == "0.66666667"
        assert sim["cost_basis"] == "90.00"  # the whole cost goes out, nothing left behind

    def test_more_than_held_is_refused(self, user, btc, two_thirds):
        from apps.portfolio.sale_simulation import SaleSimulationError

        with pytest.raises(SaleSimulationError, match="0.66666667 shares held"):
            simulate_sale(user, btc.id, Decimal("0.66666668"), today=D(2026, 6, 1))

    def test_dust_left_by_a_sale_is_not_a_position(self, client, user, btc, account, two_thirds):
        StockSplit.objects.filter(owner=user).update(ratio_from=Decimal("3"), ratio_to=Decimal("1"))  # 0.333…
        _create(client, btc, account, "SELL", "2026-03-01", "0.33333333", "100")  # leaves ≈ 3.3e-9
        assert calculate_portfolio(user)["positions"] == []
        from apps.portfolio.sale_simulation import SaleSimulationError, loss_harvest

        with pytest.raises(SaleSimulationError, match="No shares"):
            simulate_sale(user, btc.id, Decimal("0.00000001"), today=D(2026, 6, 1))
        assert loss_harvest(user, today=D(2026, 6, 1))["positions"] == []


class TestOtherOutputs:
    def test_csv_export_is_plain(self, client, btc, account):
        _create(client, btc, account, "BUY", "2026-01-10", "0.00000001", "60000")
        body = b"".join(client.get("/api/export/transactions.csv").streaming_content).decode()
        assert "0.00000001" in body and "1E-8" not in body

    def test_split_factor_is_plain(self, client, user, btc, account):
        _create(client, btc, account, "BUY", "2026-01-10", "1", "100")
        StockSplit.objects.create(
            owner=user, asset=btc, date=D(2026, 2, 1), ratio_from=Decimal("1"), ratio_to=Decimal("10")
        )
        (tx,) = client.get("/api/transactions/").json()["results"]
        assert tx["split_factor"] == "10"

    def test_history_rebuild_ignores_split_dust(self, client, user, btc, account):
        from apps.portfolio.services import holdings_timeline

        _create(client, btc, account, "BUY", "2026-01-10", "1", "90")
        StockSplit.objects.create(
            owner=user, asset=btc, date=D(2026, 2, 1), ratio_from=Decimal("3"), ratio_to=Decimal("1")
        )
        _create(client, btc, account, "SELL", "2026-03-01", "0.33333333", "100")  # leaves ≈ 3.3e-9
        for method in ("FIFO", "WAC"):
            assert holdings_timeline(user, method)[-1][1] == {}


class TestNineDecimalsEverywhere:
    def test_simulator_refuses_nine_decimals(self, client, user, btc, account):
        _two_buys(client, btc, account)
        res = client.get(f"/api/portfolio/simulate-sale/?asset_id={btc.id}&quantity=0.000000001")
        assert res.status_code == 400
        assert "8 decimals" in str(res.json())

    def test_dividend_shares(self, client, btc):
        res = client.post(
            "/api/dividends/",
            {"date": "2026-02-01", "asset": str(btc.id), "shares": "0.12345678", "gross": "1", "net": "1"},
            format="json",
        )
        assert res.status_code == 201, res.json()
        nine = {"date": "2026-03-01", "asset": str(btc.id), "shares": "0.123456789", "gross": "1", "net": "1"}
        assert client.post("/api/dividends/", nine, format="json").status_code == 400

    def test_rounding_qty_stops_at_eight(self, client):
        assert client.patch("/api/settings/", {"rounding_qty": 9}, format="json").status_code == 400
        assert client.patch("/api/settings/", {"rounding_qty": 4}, format="json").status_code == 200


class TestRoundingQtyIsDisplayOnly:
    def test_setting_never_changes_figures(self, client, user, btc, account):
        _two_buys(client, btc, account)
        exact = _position(user)

        Settings.objects.filter(user=user).update(rounding_qty=2)
        from django.core.cache import cache

        cache.clear()
        rounded_setting = _position(user)
        assert rounded_setting == exact
        assert Decimal(position_history(user, btc)["quantity"]) == Decimal("0.0138628")

    def test_default_is_eight(self, db):
        u = User.objects.create_user(username="fresh", password="x")
        assert Settings.load(u).rounding_qty == 8

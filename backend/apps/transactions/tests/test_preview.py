"""Preview of editing an operation: position before/after, nothing saved, no cache invalidated, no history."""

import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.assets.models import Account, Asset, Settings
from apps.core.cache import NS_PORTFOLIO, get_user_cache, set_user_cache
from apps.core.models import ChangeRecord
from apps.transactions.models import Transaction

User = get_user_model()


@pytest.fixture
def user(db):
    u = User.objects.create_user(username="previewuser", password="x")
    Settings.objects.create(user=u, cost_basis_method="FIFO", fiscal_cost_method="FIFO")
    return u


@pytest.fixture
def client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


@pytest.fixture
def account(user):
    return Account.objects.create(owner=user, name="Broker")


@pytest.fixture
def asset(user):
    return Asset.objects.create(owner=user, name="Apple", ticker="AAPL")


def _tx(user, asset, account, kind, day, qty, price):
    return Transaction.objects.create(
        owner=user, asset=asset, account=account, type=kind, date=day, quantity=Decimal(qty), price=Decimal(price)
    )


@pytest.mark.django_db
class TestPreviewUpdate:
    def test_shows_the_position_before_and_after_without_saving(self, client, user, asset, account):
        buy = _tx(user, asset, account, "BUY", datetime.date(2026, 1, 10), "10", "100")
        _tx(user, asset, account, "SELL", datetime.date(2026, 6, 1), "4", "150")
        set_user_cache(user.pk, NS_PORTFOLIO, {"cached": True}, timeout=300)

        res = client.post(f"/api/transactions/{buy.id}/preview-update/", {"price": "110"}, format="json")
        assert res.status_code == 200
        (position,) = res.json()["positions"]
        assert position["asset_name"] == "Apple"
        assert list(position["methods"]) == ["portfolio"]  # same method for the fiscal view: not repeated
        portfolio = position["methods"]["portfolio"]
        assert (portfolio["before"]["cost"], portfolio["after"]["cost"]) == ("600.00", "660.00")
        assert (portfolio["before"]["realized_pnl"], portfolio["after"]["realized_pnl"]) == ("200.00", "160.00")
        assert portfolio["affected_sales"] == [
            {
                "date": "2026-06-01",
                "quantity": "4.000000",
                "realized_pnl_before": "200.00",
                "realized_pnl_after": "160.00",
            }
        ]

        buy.refresh_from_db()
        assert buy.price == Decimal("100")
        assert not ChangeRecord.objects.exists()
        assert get_user_cache(user.pk, NS_PORTFOLIO) == {"cached": True}

    def test_both_methods_when_they_differ(self, client, user, asset, account):
        Settings.objects.filter(user=user).update(cost_basis_method="WAC")
        from django.core.cache import cache

        cache.clear()
        buy = _tx(user, asset, account, "BUY", datetime.date(2026, 1, 10), "10", "100")
        res = client.post(f"/api/transactions/{buy.id}/preview-update/", {"quantity": "12"}, format="json")
        methods = res.json()["positions"][0]["methods"]
        assert {m["method"] for m in methods.values()} == {"WAC", "FIFO"}
        assert methods["portfolio"]["after"]["quantity"] == "12"

    def test_warns_about_selling_more_than_held(self, client, user, asset, account):
        buy = _tx(user, asset, account, "BUY", datetime.date(2026, 1, 10), "10", "100")
        _tx(user, asset, account, "SELL", datetime.date(2026, 6, 1), "8", "150")
        res = client.post(f"/api/transactions/{buy.id}/preview-update/", {"quantity": "5"}, format="json")
        assert res.json()["warnings"] == [
            "Apple: the sale of 2026-06-01 would sell 3.000000 shares more than were held (FIFO)."
        ]

    def test_changing_the_asset_shows_both(self, client, user, asset, account):
        other = Asset.objects.create(owner=user, name="Microsoft", ticker="MSFT")
        buy = _tx(user, asset, account, "BUY", datetime.date(2026, 1, 10), "10", "100")
        res = client.post(f"/api/transactions/{buy.id}/preview-update/", {"asset": str(other.id)}, format="json")
        positions = {p["asset_name"]: p["methods"]["portfolio"] for p in res.json()["positions"]}
        assert positions["Apple"]["after"]["quantity"] == "0"
        assert positions["Microsoft"]["after"]["quantity"] == "10"
        assert Transaction.objects.get(pk=buy.pk).asset_id == asset.id

    def test_invalid_change_is_rejected(self, client, user, asset, account):
        buy = _tx(user, asset, account, "BUY", datetime.date(2026, 1, 10), "10", "100")
        assert (
            client.post(f"/api/transactions/{buy.id}/preview-update/", {"quantity": "abc"}, format="json").status_code
            == 400
        )

"""
Tests for assets views: StorageInfoView permissions, delete protection, set-price validation.
"""

import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.assets.models import Account, Asset
from apps.transactions.models import Transaction

User = get_user_model()


@pytest.fixture
def user(db):
    return User.objects.create_user(username="testuser", password="testpass123")


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="admin", password="adminpass123")


@pytest.fixture
def client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


@pytest.fixture
def admin_client(admin_user):
    c = APIClient()
    c.force_authenticate(user=admin_user)
    return c


@pytest.fixture
def asset(user):
    return Asset.objects.create(
        owner=user,
        name="Test Stock",
        ticker="TST",
        type=Asset.AssetType.STOCK,
        currency="EUR",
        current_price=Decimal("15.00"),
        price_mode=Asset.PriceMode.MANUAL,
    )


@pytest.fixture
def account(user):
    return Account.objects.create(
        owner=user,
        name="Test Broker",
        type=Account.AccountType.INVERSION,
        currency="EUR",
    )


# ---------------------------------------------------------------------------
# StorageInfoView permissions
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestStorageInfoPermission:
    def test_admin_can_access(self, admin_client):
        res = admin_client.get("/api/storage-info/")
        assert res.status_code == 200
        assert "total_mb" in res.data

    def test_regular_user_forbidden(self, client):
        res = client.get("/api/storage-info/")
        assert res.status_code == 403

    def test_anonymous_unauthorized(self, db):
        c = APIClient()
        res = c.get("/api/storage-info/")
        assert res.status_code == 401


# ---------------------------------------------------------------------------
# Asset delete protection
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAssetDeleteProtected:
    def test_delete_with_transactions_fails(self, client, user, asset, account):
        Transaction.objects.create(
            owner=user,
            asset=asset,
            account=account,
            type="BUY",
            date=datetime.date(2025, 1, 1),
            quantity=Decimal("10"),
            price=Decimal("10"),
            commission=Decimal("0"),
            tax=Decimal("0"),
        )
        res = client.delete(f"/api/assets/{asset.id}/")
        assert res.status_code == 400
        assert "Cannot delete" in res.data["detail"]

    def test_delete_without_dependencies_succeeds(self, client, asset):
        res = client.delete(f"/api/assets/{asset.id}/")
        assert res.status_code == 204


# ---------------------------------------------------------------------------
# Account delete protection
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAccountDeleteProtected:
    def test_delete_with_transactions_fails(self, client, user, asset, account):
        Transaction.objects.create(
            owner=user,
            asset=asset,
            account=account,
            type="BUY",
            date=datetime.date(2025, 1, 1),
            quantity=Decimal("10"),
            price=Decimal("10"),
            commission=Decimal("0"),
            tax=Decimal("0"),
        )
        res = client.delete(f"/api/accounts/{account.id}/")
        assert res.status_code == 400
        assert "Cannot delete" in res.data["detail"]


# ---------------------------------------------------------------------------
# Set price validation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSetPriceValidation:
    def test_set_price_success(self, client, asset):
        res = client.post(f"/api/assets/{asset.id}/set-price/", {"price": "25.50"}, format="json")
        assert res.status_code == 200
        assert Decimal(res.data["current_price"]) == Decimal("25.50")

    def test_set_price_not_manual_mode(self, client, user):
        auto_asset = Asset.objects.create(
            owner=user,
            name="Auto Stock",
            ticker="AUT",
            type=Asset.AssetType.STOCK,
            currency="EUR",
            price_mode=Asset.PriceMode.AUTO,
        )
        res = client.post(f"/api/assets/{auto_asset.id}/set-price/", {"price": "10"}, format="json")
        assert res.status_code == 400
        assert "manual" in res.data["detail"].lower()

    def test_set_price_missing_price(self, client, asset):
        res = client.post(f"/api/assets/{asset.id}/set-price/", {}, format="json")
        assert res.status_code == 400
        assert "price" in res.data["detail"].lower()

    def test_set_price_invalid_value(self, client, asset):
        res = client.post(f"/api/assets/{asset.id}/set-price/", {"price": "abc"}, format="json")
        assert res.status_code == 400
        assert "Invalid" in res.data["detail"]


# ---------------------------------------------------------------------------
# Duplicate ticker / ISIN
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAssetUniqueness:
    def test_create_with_used_ticker_is_rejected(self, client, asset):
        resp = client.post("/api/assets/", {"name": "Copy", "ticker": asset.ticker.lower()}, format="json")
        assert resp.status_code == 400
        assert "ticker" in resp.data

    def test_create_with_used_isin_is_rejected(self, client, user):
        Asset.objects.create(owner=user, name="Nvidia", ticker="NVD.F", isin="US67066G1040")
        resp = client.post("/api/assets/", {"name": "Copy", "isin": "US67066G1040"}, format="json")
        assert resp.status_code == 400
        assert "isin" in resp.data

    def test_update_keeps_its_own_ticker(self, client, asset):
        resp = client.patch(f"/api/assets/{asset.id}/", {"ticker": asset.ticker, "name": "Renamed"}, format="json")
        assert resp.status_code == 200
        assert resp.data["name"] == "Renamed"

    def test_other_users_ticker_is_allowed(self, client, asset):
        other = User.objects.create_user(username="other", password="x")
        Asset.objects.create(owner=other, name="Theirs", ticker="ZZZ")
        resp = client.post("/api/assets/", {"name": "Mine", "ticker": "ZZZ"}, format="json")
        assert resp.status_code == 201


class TestPriceHistory:
    def _history(self, rows):
        import pandas as pd

        index = pd.DatetimeIndex([r[0] for r in rows], tz="Europe/Berlin")
        cols = ["Open", "High", "Low", "Close"]
        return pd.DataFrame([r[1:] for r in rows], index=index, columns=cols)

    def test_skips_days_without_prices(self, client, asset):
        """Yahoo returns the last Xetra day as NaN: the chart must still get the other days as valid JSON."""
        from unittest.mock import patch

        from django.core.cache import cache

        cache.clear()
        nan = float("nan")
        hist = self._history(
            [
                ("2026-12-16", 10.0, 11.0, 9.0, 10.5),
                ("2026-12-17", nan, nan, nan, 10.7),
                ("2026-12-18", nan, nan, nan, nan),
            ]
        )
        with patch("yfinance.Ticker") as ticker:
            ticker.return_value.history.return_value = hist
            resp = client.get(f"/api/assets/{asset.id}/price-history/?period=1mo")
        assert resp.status_code == 200
        assert resp.json() == [
            {"time": "2026-12-16", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5},
            {"time": "2026-12-17", "open": 10.7, "high": 10.7, "low": 10.7, "close": 10.7},
        ]

    def test_empty_history(self, client, asset):
        from unittest.mock import patch

        from django.core.cache import cache

        cache.clear()
        with patch("yfinance.Ticker") as ticker:
            ticker.return_value.history.return_value = self._history([])
            resp = client.get(f"/api/assets/{asset.id}/price-history/")
        assert resp.status_code == 200
        assert resp.json() == []

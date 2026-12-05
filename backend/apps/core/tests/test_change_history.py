"""Change history: edits and deletions of financial records from the web app or an API token."""

import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.assets.models import Account, AccountSnapshot, Asset
from apps.core.history import purge_change_history
from apps.core.models import ApiToken, ChangeRecord
from apps.payroll.models import Employer, Payroll
from apps.transactions.models import Dividend

User = get_user_model()


@pytest.fixture
def user(db):
    return User.objects.create_user(username="historyuser", password="x")


@pytest.fixture
def web(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


@pytest.fixture
def mcp(user):
    _, key = ApiToken.issue(user, "Claude Desktop", ApiToken.Scope.WRITE)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {key}")
    return c


@pytest.fixture
def asset(user):
    return Asset.objects.create(owner=user, name="Apple", ticker="AAPL", currency="USD")


@pytest.fixture
def dividend(user, asset):
    return Dividend.objects.create(
        owner=user,
        asset=asset,
        date=datetime.date(2026, 11, 14),
        gross=Decimal("10"),
        tax=Decimal("1.50"),
        net=Decimal("8.50"),
    )


@pytest.mark.django_db
class TestRecording:
    def test_web_edit_logs_only_the_changed_fields(self, web, user, dividend):
        res = web.patch(f"/api/dividends/{dividend.id}/", {"net": "8.40", "gross": "10.00"}, format="json")
        assert res.status_code == 200
        record = ChangeRecord.objects.get()
        assert (record.model, record.object_id, record.action, record.source) == (
            "transactions.Dividend",
            str(dividend.id),
            "UPDATE",
            "WEB",
        )
        assert record.changes == {"net": ["8.50", "8.40"]}
        assert record.owner == user

    def test_edit_without_changes_logs_nothing(self, web, dividend):
        web.patch(f"/api/dividends/{dividend.id}/", {"net": "8.50"}, format="json")
        assert not ChangeRecord.objects.exists()

    def test_token_edit_logs_the_token(self, mcp, dividend):
        assert mcp.patch(f"/api/dividends/{dividend.id}/", {"tax": "1.60"}, format="json").status_code == 200
        record = ChangeRecord.objects.get()
        assert (record.source, record.token_name) == ("MCP", "Claude Desktop")

    def test_web_delete_keeps_the_whole_record(self, web, dividend, asset):
        assert web.delete(f"/api/dividends/{dividend.id}/").status_code == 204
        record = ChangeRecord.objects.get()
        assert record.action == "DELETE"
        assert record.changes["asset"] == str(asset.id)
        assert (record.changes["date"], record.changes["net"]) == ("2026-11-14", "8.50")

    def test_payslip_bulk_delete_is_logged(self, web, user):
        employer = Employer.objects.create(owner=user, name="ACME")
        ids = [
            Payroll.objects.create(
                owner=user,
                employer=employer,
                period_start=datetime.date(2026, m, 1),
                period_end=datetime.date(2026, m, 28),
                gross=Decimal("3000"),
                ss_employee=Decimal("200"),
                irpf_withholding=Decimal("500"),
                net=Decimal("2300"),
            ).id
            for m in (9, 10)
        ]
        res = web.post("/api/payrolls/bulk-delete/", {"ids": [str(i) for i in ids]}, format="json")
        assert res.json() == {"deleted": 2}
        assert ChangeRecord.objects.filter(model="payroll.Payroll", action="DELETE").count() == 2


@pytest.mark.django_db
class TestSnapshots:
    @pytest.fixture
    def accounts(self, user):
        return (
            Account.objects.create(owner=user, name="BBVA"),
            Account.objects.create(owner=user, name="Trade Republic"),
        )

    def test_overwriting_a_snapshot_is_logged(self, mcp, accounts):
        bbva, _ = accounts
        AccountSnapshot.objects.create(
            owner=bbva.owner, account=bbva, date=datetime.date(2026, 11, 2), balance=100, note="Viaje a Egipto"
        )
        res = mcp.post(
            "/api/accounts/bulk-snapshot/",
            {"date": "2026-11-02", "snapshots": [{"account": str(bbva.id), "balance": "100.00", "note": ""}]},
            format="json",
        )
        assert res.status_code == 201
        record = ChangeRecord.objects.get()
        assert (record.model, record.source, record.changes) == (
            "assets.AccountSnapshot",
            "MCP",
            {"note": ["Viaje a Egipto", ""]},
        )

    def test_editing_the_latest_snapshot_updates_the_balance(self, web, accounts):
        bbva, _ = accounts
        AccountSnapshot.objects.create(owner=bbva.owner, account=bbva, date=datetime.date(2026, 11, 1), balance=100)
        latest = AccountSnapshot.objects.create(
            owner=bbva.owner, account=bbva, date=datetime.date(2026, 12, 1), balance=200
        )
        latest._sync_account_balance()
        web.patch(f"/api/account-snapshots/{latest.id}/", {"balance": "250.00"}, format="json")
        bbva.refresh_from_db()
        assert bbva.balance == Decimal("250")

    def test_moving_the_latest_snapshot_back_resyncs_the_balance(self, web, accounts):
        bbva, _ = accounts
        AccountSnapshot.objects.create(owner=bbva.owner, account=bbva, date=datetime.date(2026, 11, 1), balance=100)
        latest = AccountSnapshot.objects.create(
            owner=bbva.owner, account=bbva, date=datetime.date(2026, 12, 1), balance=200
        )
        web.patch(f"/api/account-snapshots/{latest.id}/", {"date": "2026-10-01"}, format="json")
        bbva.refresh_from_db()
        assert bbva.balance == Decimal("100")

    def test_moving_a_snapshot_to_another_account_resyncs_both(self, web, accounts):
        bbva, tr = accounts
        AccountSnapshot.objects.create(owner=bbva.owner, account=bbva, date=datetime.date(2026, 11, 1), balance=100)
        moved = AccountSnapshot.objects.create(
            owner=bbva.owner, account=bbva, date=datetime.date(2026, 12, 1), balance=200
        )
        assert (
            web.patch(f"/api/account-snapshots/{moved.id}/", {"account": str(tr.id)}, format="json").status_code == 200
        )
        bbva.refresh_from_db()
        tr.refresh_from_db()
        assert (bbva.balance, tr.balance) == (Decimal("100"), Decimal("200"))


@pytest.mark.django_db
class TestHistoryEndpoint:
    def test_lists_own_records_with_filters(self, web, mcp, user, dividend):
        other = User.objects.create_user(username="other", password="x")
        ChangeRecord.objects.create(
            owner=other, model="transactions.Dividend", object_id="x", action="DELETE", source="WEB"
        )
        mcp.patch(f"/api/dividends/{dividend.id}/", {"tax": "1.60"}, format="json")
        web.patch(f"/api/dividends/{dividend.id}/", {"tax": "1.70"}, format="json")

        rows = web.get("/api/change-history/").json()["results"]
        assert [r["source"] for r in rows] == ["WEB", "MCP"]  # newest first, no other user's
        only_mcp = web.get("/api/change-history/", {"source": "MCP", "object_id": str(dividend.id)}).json()
        assert only_mcp["count"] == 1 and only_mcp["results"][0]["changes"] == {"tax": ["1.50", "1.60"]}

    def test_read_token_can_query_but_nobody_writes_through_the_api(self, user):
        _, key = ApiToken.issue(user, "ro", ApiToken.Scope.READ)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {key}")
        assert c.get("/api/change-history/").status_code == 200
        web = APIClient()
        web.force_authenticate(user=user)
        assert web.post("/api/change-history/", {}, format="json").status_code == 405


@pytest.mark.django_db
class TestRetention:
    def _record(self, user, days_ago):
        return ChangeRecord.objects.create(
            owner=user,
            model="transactions.Dividend",
            object_id="x",
            action="UPDATE",
            source="WEB",
            changed_at=timezone.now() - datetime.timedelta(days=days_ago),
        )

    def test_purges_records_older_than_the_retention(self, user, settings):
        settings.CHANGE_HISTORY_RETENTION_DAYS = 1825
        old, recent = self._record(user, 1826), self._record(user, 1800)
        assert purge_change_history() == 1
        assert list(ChangeRecord.objects.all()) == [recent]
        assert not ChangeRecord.objects.filter(pk=old.pk).exists()

    def test_zero_keeps_everything(self, user, settings):
        settings.CHANGE_HISTORY_RETENTION_DAYS = 0
        self._record(user, 10000)
        assert purge_change_history() == 0
        assert ChangeRecord.objects.count() == 1

    def test_command_takes_the_days(self, user, capsys):
        self._record(user, 40)
        self._record(user, 10)
        call_command("purge_change_history", days=30)
        assert ChangeRecord.objects.count() == 1
        assert "1 change records older than 30 days deleted" in capsys.readouterr().out

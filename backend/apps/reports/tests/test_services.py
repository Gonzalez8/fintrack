"""
Tests for report service functions: year_summary, patrimonio_evolution,
monthly_savings, annual_savings, savings_projection.
"""

import calendar
import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.assets.models import Account, AccountSnapshot, Asset, Settings
from apps.payroll.models import Employer, Payroll
from apps.reports.models import SavingsGoal
from apps.reports.services import (
    annual_savings,
    closed_month,
    monthly_savings,
    patrimonio_evolution,
    savings_projection,
    year_summary,
)
from apps.transactions.models import Dividend, Interest, OtherIncome, Transaction

User = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def user(db):
    return User.objects.create_user(username="reportuser", password="testpass123")


@pytest.fixture
def settings_fifo(user):
    s = Settings.load(user)
    s.cost_basis_method = Settings.CostBasisMethod.FIFO
    s.save()
    return s


@pytest.fixture
def account(user):
    return Account.objects.create(
        owner=user,
        name="Main Account",
        type=Account.AccountType.OPERATIVA,
        currency="EUR",
        balance=Decimal("0"),
    )


@pytest.fixture
def asset(user):
    return Asset.objects.create(
        owner=user,
        name="Test Stock",
        ticker="TST",
        type=Asset.AssetType.STOCK,
        currency="EUR",
        current_price=Decimal("20.00"),
    )


@pytest.fixture
def asset_b(user):
    return Asset.objects.create(
        owner=user,
        name="Bond ETF",
        ticker="BND",
        type=Asset.AssetType.ETF,
        currency="EUR",
        current_price=Decimal("50.00"),
    )


def _snap(user, account, date, balance):
    s = AccountSnapshot.objects.create(
        owner=user,
        account=account,
        date=date,
        balance=Decimal(str(balance)),
    )
    s._sync_account_balance()
    return s


def _tx(user, asset, account, tx_type, date, qty, price):
    return Transaction.objects.create(
        owner=user,
        asset=asset,
        account=account,
        type=tx_type,
        date=date,
        quantity=Decimal(str(qty)),
        price=Decimal(str(price)),
        commission=Decimal("0"),
        tax=Decimal("0"),
    )


# ---------------------------------------------------------------------------
# year_summary
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestYearSummary:
    def test_empty(self, user, settings_fifo):
        result = year_summary(user)
        assert result == []

    def test_dividends_only(self, user, settings_fifo, asset):
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2024, 6, 15),
            gross=Decimal("100"),
            tax=Decimal("15"),
            net=Decimal("85"),
        )
        result = year_summary(user)
        assert len(result) == 1
        assert result[0]["year"] == 2024
        assert Decimal(result[0]["dividends_gross"]) == Decimal("100")
        assert Decimal(result[0]["dividends_net"]) == Decimal("85")

    def test_dividends_tax_includes_domestic_retention(self, user, settings_fifo, asset):
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2025, 6, 15),
            gross=Decimal("100"),
            tax=Decimal("15"),
            domestic_tax=Decimal("19"),
            net=Decimal("66"),
        )
        y = year_summary(user)[0]
        assert Decimal(y["dividends_tax"]) == Decimal("34")
        assert Decimal(y["dividends_tax_domestic"]) == Decimal("19")

    def test_mixed_data(self, user, settings_fifo, asset, account):
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2024, 3, 1),
            gross=Decimal("50"),
            tax=Decimal("5"),
            net=Decimal("45"),
        )
        Interest.objects.create(
            owner=user,
            account=account,
            date_start=datetime.date(2024, 1, 1),
            date_end=datetime.date(2024, 3, 31),
            gross=Decimal("30"),
            net=Decimal("25"),
        )
        result = year_summary(user)
        assert len(result) == 1
        y = result[0]
        assert Decimal(y["dividends_net"]) == Decimal("45")
        assert Decimal(y["interests_net"]) == Decimal("25")
        assert Decimal(y["total_income"]) == Decimal("70")  # 45 + 25 + 0 realized

    def test_multi_year(self, user, settings_fifo, asset):
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2023, 6, 1),
            gross=Decimal("10"),
            tax=Decimal("1"),
            net=Decimal("9"),
        )
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2024, 6, 1),
            gross=Decimal("20"),
            tax=Decimal("2"),
            net=Decimal("18"),
        )
        result = year_summary(user)
        assert len(result) == 2
        assert result[0]["year"] == 2023
        assert result[1]["year"] == 2024

    def test_payrolls_only(self, user, settings_fifo):
        employer = Employer.objects.create(owner=user, name="ACME")
        Payroll.objects.create(
            owner=user,
            employer=employer,
            period_start=datetime.date(2024, 1, 1),
            period_end=datetime.date(2024, 1, 31),
            concept="Mensual",
            gross=Decimal("3000"),
            ss_employee=Decimal("190"),
            irpf_withholding=Decimal("400"),
            net=Decimal("2410"),
        )
        result = year_summary(user)
        assert len(result) == 1
        y = result[0]
        assert y["year"] == 2024
        assert Decimal(y["payroll_gross"]) == Decimal("3000")
        assert Decimal(y["payroll_net"]) == Decimal("2410")
        # Investments-only total stays at 0; full total includes net payroll.
        assert Decimal(y["total_income"]) == Decimal("0")
        assert Decimal(y["total_with_payroll"]) == Decimal("2410")

    def test_payroll_uses_base_irpf_when_present(self, user, settings_fifo):
        """When base_irpf is filled, it overrides gross for the gross-subject
        figure — matches the Modo Renta convention used by the fiscal tab."""
        employer = Employer.objects.create(owner=user, name="ACME")
        Payroll.objects.create(
            owner=user,
            employer=employer,
            period_start=datetime.date(2024, 6, 1),
            period_end=datetime.date(2024, 6, 30),
            concept="Bonus",
            gross=Decimal("5000"),
            base_irpf=Decimal("4800"),  # below gross (e.g. dietas exentas)
            ss_employee=Decimal("0"),
            irpf_withholding=Decimal("1200"),
            net=Decimal("3800"),
        )
        result = year_summary(user)
        assert Decimal(result[0]["payroll_gross"]) == Decimal("4800")

    def test_payroll_combined_with_investments(self, user, settings_fifo, asset, account):
        """Investments total and total-with-payroll diverge by net payroll."""
        employer = Employer.objects.create(owner=user, name="ACME")
        Dividend.objects.create(
            owner=user,
            asset=asset,
            date=datetime.date(2024, 3, 1),
            gross=Decimal("50"),
            tax=Decimal("5"),
            net=Decimal("45"),
        )
        Interest.objects.create(
            owner=user,
            account=account,
            date_start=datetime.date(2024, 1, 1),
            date_end=datetime.date(2024, 3, 31),
            gross=Decimal("30"),
            net=Decimal("25"),
        )
        Payroll.objects.create(
            owner=user,
            employer=employer,
            period_start=datetime.date(2024, 1, 1),
            period_end=datetime.date(2024, 1, 31),
            concept="Mensual",
            gross=Decimal("2000"),
            ss_employee=Decimal("120"),
            irpf_withholding=Decimal("280"),
            net=Decimal("1600"),
        )
        y = year_summary(user)[0]
        assert Decimal(y["total_income"]) == Decimal("70")  # 45 + 25
        assert Decimal(y["total_with_payroll"]) == Decimal("1670")  # 70 + 1600


# ---------------------------------------------------------------------------
# patrimonio_evolution
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestPatrimonioEvolution:
    def test_empty(self, user, settings_fifo):
        result = patrimonio_evolution(user)
        assert result == []

    def test_snapshots_only(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 5000)
        _snap(user, account, datetime.date(2024, 2, 28), 5500)

        result = patrimonio_evolution(user)
        assert len(result) >= 2
        jan = next(m for m in result if m["month"] == "2024-01")
        feb = next(m for m in result if m["month"] == "2024-02")
        assert Decimal(jan["cash"]) == Decimal("5000")
        assert Decimal(feb["cash"]) == Decimal("5500")

    def test_with_transactions(self, user, settings_fifo, account, asset):
        _snap(user, account, datetime.date(2024, 1, 31), 5000)
        _tx(user, asset, account, "BUY", datetime.date(2024, 1, 15), 10, 20)

        result = patrimonio_evolution(user)
        assert len(result) >= 1
        jan = next(m for m in result if m["month"] == "2024-01")
        assert Decimal(jan["cash"]) == Decimal("5000")

    def test_purchase_after_the_photo_is_not_counted_twice(self, user, settings_fifo, account, asset):
        """1,000 € photographed on 1 March, 500 € invested on the 9th: March shows 500 cash + 500 invested."""
        _snap(user, account, datetime.date(2024, 3, 1), 1000)
        _tx(user, asset, account, "BUY", datetime.date(2024, 3, 9), 25, 20)
        _snap(user, account, datetime.date(2024, 4, 1), 500)

        result = {m["month"]: m for m in patrimonio_evolution(user)}
        march, april = result["2024-03"], result["2024-04"]
        assert (Decimal(march["cash_snapshot"]), Decimal(march["cash"])) == (1000, 500)
        assert Decimal(march["investments"]) == 500
        # The April photo already reflects the purchase: nothing to adjust
        assert (Decimal(april["cash"]), Decimal(april["cash_snapshot"])) == (500, 500)

    def test_sale_after_the_photo_returns_cash(self, user, settings_fifo, account, asset):
        _tx(user, asset, account, "BUY", datetime.date(2024, 2, 10), 25, 20)
        _snap(user, account, datetime.date(2024, 3, 1), 1000)
        _tx(user, asset, account, "SELL", datetime.date(2024, 3, 20), 25, 24)

        march = next(m for m in patrimonio_evolution(user) if m["month"] == "2024-03")
        assert Decimal(march["cash"]) == 1600

    def test_current_month_discounts_operations_after_the_last_photo(self, user, settings_fifo, account, asset):
        from django.utils import timezone

        today = timezone.localdate()
        if today.day == 1:
            pytest.skip("needs a day after the photo in the current month")
        _snap(user, account, today.replace(day=1), 1000)
        _tx(user, asset, account, "BUY", today, 10, 20)

        current = patrimonio_evolution(user)[-1]
        assert current["month"] == today.strftime("%Y-%m")
        assert Decimal(current["cash"]) == 800


# ---------------------------------------------------------------------------
# monthly_savings
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestMonthlySavings:
    def test_no_snapshots(self, user, settings_fifo):
        result = monthly_savings(user)
        assert result == {"months": [], "stats": None, "open_month": None}

    def test_sequential_snapshots(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 5000)
        _snap(user, account, datetime.date(2024, 2, 28), 5500)
        _snap(user, account, datetime.date(2024, 3, 31), 6200)

        result = monthly_savings(user)
        months = result["months"]
        assert len(months) == 3

        # First month has no delta (no previous)
        assert months[0]["cash_delta"] is None
        assert months[0]["real_savings"] is None

        # Second month: delta = 5500 - 5000 = 500
        assert Decimal(months[1]["cash_delta"]) == Decimal("500")

        # Third month: delta = 6200 - 5500 = 700
        assert Decimal(months[2]["cash_delta"]) == Decimal("700")

    def test_stats_computation(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        _snap(user, account, datetime.date(2024, 2, 28), 1500)
        _snap(user, account, datetime.date(2024, 3, 31), 1200)

        result = monthly_savings(user)
        stats = result["stats"]
        assert stats is not None
        assert Decimal(stats["current_cash"]) == Decimal("1200")
        assert stats["best_month"] is not None
        assert stats["worst_month"] is not None

    def test_date_filtering(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        _snap(user, account, datetime.date(2024, 2, 28), 1500)
        _snap(user, account, datetime.date(2024, 3, 31), 2000)

        result = monthly_savings(user, start_date="2024-02", end_date="2024-02")
        months = result["months"]
        assert len(months) == 1
        assert months[0]["month"] == "2024-02"

    def test_with_transactions(self, user, settings_fifo, account, asset):
        _snap(user, account, datetime.date(2024, 1, 31), 5000)
        _snap(user, account, datetime.date(2024, 2, 28), 4500)
        _tx(user, asset, account, "BUY", datetime.date(2024, 2, 15), 10, 20)

        result = monthly_savings(user)
        months = result["months"]
        feb = next(m for m in months if m["month"] == "2024-02")
        # Cash delta = 4500 - 5000 = -500
        assert Decimal(feb["cash_delta"]) == Decimal("-500")
        # Investment cost delta = 200 (10 * 20)
        assert Decimal(feb["investment_cost_delta"]) == Decimal("200")
        # Real savings = -500 + 200 = -300
        assert Decimal(feb["real_savings"]) == Decimal("-300")

    def test_income_and_estimated_spending(self, user, settings_fifo, account, asset):
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        _snap(user, account, datetime.date(2024, 2, 29), 1800)
        Payroll.objects.create(
            owner=user,
            employer=Employer.objects.create(owner=user, name="ACME"),
            period_start=datetime.date(2024, 2, 1),
            period_end=datetime.date(2024, 2, 29),
            gross=Decimal("2000"),
            ss_employee=Decimal("100"),
            irpf_withholding=Decimal("300"),
            net=Decimal("1600"),
        )
        OtherIncome.objects.create(
            owner=user, date=datetime.date(2024, 2, 5), description="Rent", amount=Decimal("390")
        )
        Dividend.objects.create(owner=user, asset=asset, date=datetime.date(2024, 2, 10), gross=12, tax=2, net=10)

        jan, feb = monthly_savings(user)["months"]
        assert jan["income_total"] == "0.00" and jan["estimated_spending"] is None
        assert (feb["income_payroll"], feb["income_other"], feb["income_investment"]) == ("1600.00", "390.00", "10.00")
        assert Decimal(feb["income_total"]) == Decimal("2000")
        # Saved 800 of the 2000 that came in → 1200 spent
        assert feb["estimated_spending"] == "1200.00"

        year = annual_savings(user)[0]
        assert (year["income_other"], year["total_income"]) == ("390.00", "2000.00")
        assert year["total_estimated_spending"] == "1200.00"

    def test_other_income_of_another_user_is_ignored(self, user, settings_fifo, account):
        other = User.objects.create_user(username="someone", password="x")
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        OtherIncome.objects.create(owner=other, date=datetime.date(2024, 1, 5), description="X", amount=Decimal("50"))
        assert monthly_savings(user)["months"][0]["income_other"] == "0.00"

    def test_purchases_after_the_snapshot_count_next_month(self, user, settings_fifo, account, asset):
        """Cash and money invested are measured on the same day: a buy after the month's snapshot moves to the next
        month, together with the cash drop it causes."""
        _snap(user, account, datetime.date(2026, 2, 1), 5000)
        _snap(user, account, datetime.date(2026, 3, 1), 6000)
        _snap(user, account, datetime.date(2026, 4, 1), 6000)
        _tx(user, asset, account, "BUY", datetime.date(2026, 3, 9), 50, 20)  # 1,000 € after the 1 March snapshot

        _, march, april = monthly_savings(user)["months"]
        assert (Decimal(march["cash_delta"]), Decimal(march["investment_cost_delta"])) == (1000, 0)
        # April: the cash spent on the buy (balance stayed flat with the income) and the 1,000 € invested
        assert Decimal(april["investment_cost_delta"]) == 1000
        assert Decimal(april["real_savings"]) == 1000

    def test_income_follows_the_snapshot_dates(self, user, settings_fifo, account):
        """Snapshots on the 1st record the previous month: its payslip belongs to that savings period."""
        employer = Employer.objects.create(owner=user, name="ACME")
        for month, end in ((9, 30), (10, 31)):
            Payroll.objects.create(
                owner=user,
                employer=employer,
                period_start=datetime.date(2026, month, 1),
                period_end=datetime.date(2026, month, end),
                gross=Decimal("4000"),
                ss_employee=Decimal("200"),
                irpf_withholding=Decimal("800"),
                net=Decimal("3000"),
            )
        _snap(user, account, datetime.date(2026, 10, 1), 10000)
        _snap(user, account, datetime.date(2026, 11, 2), 12500)
        OtherIncome.objects.create(
            owner=user, date=datetime.date(2026, 11, 5), description="Rent", amount=Decimal("400")
        )

        september, october = monthly_savings(user)["months"]
        # The 01/10 photo closes September; its payslip (30/09) is before the first photo: nothing to compare it with
        assert (september["month"], september["income_total"]) == ("2026-09", "0.00")
        # The 02/11 photo closes October, measured 01/10 → 02/11: October's payslip; the rent of 05/11 waits
        assert october["month"] == "2026-10"
        assert (october["income_payroll"], october["income_other"]) == ("3000.00", "0.00")
        assert october["estimated_spending"] == "500.00"


def _payslip(user, employer, year, month, net="3000", payroll_type=Payroll.PayrollType.MONTHLY):
    end = datetime.date(year, month, calendar.monthrange(year, month)[1])
    return Payroll.objects.create(
        owner=user,
        employer=employer,
        period_start=end.replace(day=1),
        period_end=end,
        payroll_type=payroll_type,
        gross=Decimal(net) + 1000,
        ss_employee=Decimal("200"),
        irpf_withholding=Decimal("800"),
        net=Decimal(net),
    )


@pytest.fixture
def december_2026(monkeypatch):
    monkeypatch.setattr("apps.reports.services.timezone.localdate", lambda: datetime.date(2026, 12, 5))


@pytest.mark.django_db
class TestClosedMonths:
    """Each row is the month its photo closes: a photo on the 1st–10th closes the previous month."""

    @pytest.mark.parametrize(
        ("day", "expected"),
        [
            (datetime.date(2026, 12, 1), "2026-11"),
            (datetime.date(2026, 12, 10), "2026-11"),
            (datetime.date(2026, 12, 11), "2026-12"),
            (datetime.date(2026, 12, 29), "2026-12"),
            (datetime.date(2027, 1, 2), "2026-12"),
        ],
    )
    def test_closed_month(self, day, expected):
        assert closed_month(day) == expected

    def test_photos_on_the_first_close_the_previous_month_and_flag_a_missing_payslip(
        self, user, settings_fifo, account, december_2026
    ):
        employer = Employer.objects.create(owner=user, name="ACME")
        _payslip(user, employer, 2026, 10)  # November's payslip is not recorded yet
        _snap(user, account, datetime.date(2026, 10, 1), 10000)
        _snap(user, account, datetime.date(2026, 11, 1), 12500)
        _snap(user, account, datetime.date(2026, 12, 1), 15500)

        result = monthly_savings(user)
        september, october, november = result["months"]
        assert [m["month"] for m in result["months"]] == ["2026-09", "2026-10", "2026-11"]
        assert october["snapshot_date"] == "2026-11-01"
        assert (october["income_payroll"], october["estimated_spending"], october["payroll_status"]) == (
            "3000.00",
            "500.00",
            "OK",
        )
        assert october["provisional_spending"] is None
        # The savings come from the photos, so they stand; the spending would be short by a whole payslip, so only
        # a provisional one assuming October's net (3,000) was paid again: 3,000 in − 3,000 saved
        assert Decimal(november["real_savings"]) == 3000
        assert (november["payroll_status"], november["estimated_spending"]) == ("PENDING", None)
        assert november["provisional_spending"] == "0.00"
        # December has not been closed by any photo: no row, only open
        assert result["open_month"] == "2026-12"

        _payslip(user, employer, 2026, 11)
        november = monthly_savings(user)["months"][-1]
        assert (november["payroll_status"], november["estimated_spending"]) == ("OK", "0.00")
        assert november["provisional_spending"] is None

    def test_last_candidate_photo_closes_the_month(self, user, settings_fifo, account, december_2026):
        _snap(user, account, datetime.date(2026, 10, 30), 1000)
        _snap(user, account, datetime.date(2026, 11, 29), 1500)
        _snap(user, account, datetime.date(2026, 12, 1), 1700)  # also closes November, and is later

        october, november = monthly_savings(user)["months"]
        assert (october["month"], november["month"]) == ("2026-10", "2026-11")
        assert (november["snapshot_date"], november["cash_delta"]) == ("2026-12-01", "700.00")

    def test_month_end_photo_closes_its_own_month(self, user, settings_fifo, account, december_2026):
        _snap(user, account, datetime.date(2026, 11, 2), 1000)
        _snap(user, account, datetime.date(2026, 12, 29), 1500)

        result = monthly_savings(user)
        assert [m["month"] for m in result["months"]] == ["2026-10", "2026-12"]
        assert result["open_month"] is None  # December is already closed and January has not started

    def test_skipped_photo_covers_two_months(self, user, settings_fifo, account, december_2026):
        employer = Employer.objects.create(owner=user, name="ACME")
        for month in (9, 10, 11):
            _payslip(user, employer, 2026, month)
        _snap(user, account, datetime.date(2026, 9, 1), 1000)
        _snap(user, account, datetime.date(2026, 10, 1), 2000)
        _snap(user, account, datetime.date(2026, 12, 1), 6000)  # no photo on 1 November

        result = monthly_savings(user)
        _, september, november = result["months"]
        assert (september["months_covered"], november["months_covered"]) == (1, 2)
        # Two payslips for the two months: nothing missing
        assert (november["income_payroll"], november["payroll_status"]) == ("6000.00", "OK")
        # 1,000 + 4,000 over three months
        assert result["stats"]["avg_monthly_delta"] == "1666.67"

    def test_extra_payslip_does_not_replace_the_monthly_one(self, user, settings_fifo, account, december_2026):
        employer = Employer.objects.create(owner=user, name="ACME")
        _payslip(user, employer, 2026, 10)
        _payslip(user, employer, 2026, 11, payroll_type=Payroll.PayrollType.BONUS)
        _snap(user, account, datetime.date(2026, 10, 1), 1000)
        _snap(user, account, datetime.date(2026, 11, 1), 2000)
        _snap(user, account, datetime.date(2026, 12, 1), 3000)

        assert monthly_savings(user)["months"][-1]["payroll_status"] == "PENDING"

    def test_without_payslips_nothing_is_missing(self, user, settings_fifo, account, december_2026):
        _snap(user, account, datetime.date(2026, 10, 1), 1000)
        _snap(user, account, datetime.date(2026, 11, 1), 2000)
        assert {m["payroll_status"] for m in monthly_savings(user)["months"]} == {"OK"}

    def test_months_without_salary_after_the_grace_period(self, user, settings_fifo, account, monkeypatch):
        """Laid off for three months: once PAYSLIP_GRACE_DAYS have passed the months are computed with the income
        there is (rent of a room) and labelled NOT_RECORDED; only the latest one is still pending."""
        employer = Employer.objects.create(owner=user, name="ACME")
        _payslip(user, employer, 2026, 6)
        _snap(user, account, datetime.date(2026, 6, 1), 7500)
        for month in range(7, 12):
            _snap(user, account, datetime.date(2026, month, 1), 10000 - (month - 7) * 500)
            OtherIncome.objects.create(
                owner=user, date=datetime.date(2026, month, 15), description="Room", amount=Decimal("400")
            )
        monkeypatch.setattr("apps.reports.services.timezone.localdate", lambda: datetime.date(2026, 11, 20))

        _, june, july, august, september, october = monthly_savings(user)["months"]
        assert june["payroll_status"] == "OK"
        assert [m["payroll_status"] for m in (july, august, september)] == ["NOT_RECORDED"] * 3
        # 400 of rent in, 500 less in the account → 900 spent
        assert (july["estimated_spending"], july["provisional_spending"]) == ("900.00", None)
        # Closed by the 1 November photo, 19 days ago: maybe the PDF has not arrived
        assert (october["payroll_status"], october["estimated_spending"]) == ("PENDING", None)
        assert october["provisional_spending"] == "3900.00"  # 3,000 of June's net + 400 − (−500)

    def test_notes_show_in_the_month_their_photo_closes(self, user, settings_fifo, account, december_2026):
        AccountSnapshot.objects.create(
            owner=user, account=account, date=datetime.date(2026, 12, 1), balance=1000, note="Viaje"
        )
        (november,) = monthly_savings(user)["months"]
        assert november["month"] == "2026-11"
        assert [c["note"] for c in november["comments"]] == ["Viaje"]

    def test_date_filter_keeps_the_change_from_the_previous_row(self, user, settings_fifo, account, december_2026):
        _snap(user, account, datetime.date(2026, 10, 1), 1000)
        _snap(user, account, datetime.date(2026, 11, 1), 1600)

        (october,) = monthly_savings(user, start_date="2026-10")["months"]
        assert october["cash_delta"] == "600.00"


# ---------------------------------------------------------------------------
# annual_savings
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAnnualSavings:
    def test_yearly_aggregation(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        _snap(user, account, datetime.date(2024, 2, 28), 1500)
        _snap(user, account, datetime.date(2024, 3, 31), 2000)

        result = annual_savings(user)
        assert len(result) == 1
        year = result[0]
        assert year["year"] == 2024
        assert year["months_count"] == 3
        assert Decimal(year["cash_end"]) == Decimal("2000")

    def test_multi_year(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2023, 12, 31), 5000)
        _snap(user, account, datetime.date(2024, 6, 30), 8000)

        result = annual_savings(user)
        assert len(result) == 2
        assert result[0]["year"] == 2023
        assert result[1]["year"] == 2024

    def test_year_is_january_to_december_closed_in_january(self, user, settings_fifo, account):
        employer = Employer.objects.create(owner=user, name="ACME")
        for month in range(1, 12):  # December's payslip is missing
            _payslip(user, employer, 2026, month)
        for month in range(1, 13):
            _snap(user, account, datetime.date(2026, month, 1), 1000 * month)
        _snap(user, account, datetime.date(2027, 1, 2), 13000)

        y2025, y2026 = annual_savings(user)
        assert (y2025["year"], y2025["months_count"]) == (2025, 1)
        assert (y2026["year"], y2026["months_count"], y2026["cash_end"]) == (2026, 12, "13000.00")
        assert y2026["income_payroll"] == "33000.00"  # January to November
        assert y2026["spending_incomplete"] is True
        assert y2025["spending_incomplete"] is False

    def test_yoy_growth(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2023, 12, 31), 5000)
        _snap(user, account, datetime.date(2024, 12, 31), 8000)

        result = annual_savings(user)
        assert result[0]["patrimony_growth"] is None  # First year
        assert result[1]["patrimony_growth"] is not None  # Second year has growth


# ---------------------------------------------------------------------------
# savings_projection
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestSavingsProjection:
    def test_scenarios(self, user, settings_fifo, account):
        # Create enough data for trimmed mean
        for i in range(1, 13):
            _snap(user, account, datetime.date(2024, i, 28), 1000 + i * 500)

        goal = SavingsGoal.objects.create(
            owner=user,
            name="Test Goal",
            target_amount=Decimal("50000"),
        )
        result = savings_projection(user, goal.id)

        assert "scenarios" in result
        assert "conservative" in result["scenarios"]
        assert "average" in result["scenarios"]
        assert "optimistic" in result["scenarios"]

        # Conservative rate < average < optimistic
        c = Decimal(result["scenarios"]["conservative"]["monthly_rate"])
        a = Decimal(result["scenarios"]["average"]["monthly_rate"])
        o = Decimal(result["scenarios"]["optimistic"]["monthly_rate"])
        assert c < a < o

    def test_on_track_with_deadline(self, user, settings_fifo, account):
        for i in range(1, 7):
            _snap(user, account, datetime.date(2024, i, 28), 1000 + i * 1000)

        goal = SavingsGoal.objects.create(
            owner=user,
            name="Short Goal",
            target_amount=Decimal("10000"),
            deadline=datetime.date(2030, 12, 31),
        )
        result = savings_projection(user, goal.id)
        assert result["on_track"] is not None  # Should have a boolean value

    def test_no_deadline(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 1000)
        _snap(user, account, datetime.date(2024, 2, 28), 2000)

        goal = SavingsGoal.objects.create(
            owner=user,
            name="No Deadline",
            target_amount=Decimal("50000"),
        )
        result = savings_projection(user, goal.id)
        assert result["on_track"] is None
        assert result["deadline_shortfall"] is None

    def test_goal_not_found(self, user, settings_fifo):
        import uuid

        with pytest.raises(SavingsGoal.DoesNotExist):
            savings_projection(user, uuid.uuid4())

    def test_base_type_cash(self, user, settings_fifo, account):
        _snap(user, account, datetime.date(2024, 1, 31), 5000)
        _snap(user, account, datetime.date(2024, 2, 28), 6000)

        goal = SavingsGoal.objects.create(
            owner=user,
            name="Cash Goal",
            target_amount=Decimal("20000"),
            base_type="CASH",
        )
        result = savings_projection(user, goal.id)
        # Current patrimony should be based on cash only
        assert Decimal(result["current_patrimony"]) == Decimal("6000.00")

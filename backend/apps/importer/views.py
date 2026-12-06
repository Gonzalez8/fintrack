import base64
import json
from datetime import UTC, datetime

from django.db import transaction as db_transaction
from django.http import HttpResponse
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assets.models import Account, AccountSnapshot, Asset, PortfolioSnapshot, Settings
from apps.assets.serializers import SettingsSerializer
from apps.core.cache import FINANCIAL_NAMESPACES, NS_SETTINGS, invalidate_user_cache
from apps.core.models import ChangeRecord, UserAvatar
from apps.core.serializers import AvatarSerializer
from apps.payroll.models import Employer, Payroll
from apps.realestate.models import Amortization, Lease, Property, RentalExpense
from apps.reports.models import SavingsGoal
from apps.transactions.models import Dividend, DividendSuggestion, Interest, OtherIncome, StockSplit, Transaction

from .serializers import (
    BackupAccountSerializer,
    BackupAccountSnapshotSerializer,
    BackupAmortizationSerializer,
    BackupAssetSerializer,
    BackupChangeRecordSerializer,
    BackupDividendSerializer,
    BackupDividendSuggestionSerializer,
    BackupEmployerSerializer,
    BackupInterestSerializer,
    BackupLeaseSerializer,
    BackupOtherIncomeSerializer,
    BackupPayrollSerializer,
    BackupPortfolioSnapshotSerializer,
    BackupPropertySerializer,
    BackupRentalExpenseSerializer,
    BackupSavingsGoalSerializer,
    BackupSettingsSerializer,
    BackupStockSplitSerializer,
    BackupTransactionSerializer,
)


def _export_avatar(user):
    avatar = UserAvatar.objects.filter(user=user).first()
    if avatar is None:
        return None
    return {"content_type": avatar.content_type, "data": base64.b64encode(bytes(avatar.data)).decode()}


# Deleted children first so PROTECT foreign keys never block the wipe
_RESTORED_MODELS = (
    DividendSuggestion,
    StockSplit,
    Dividend,
    Interest,
    OtherIncome,
    Transaction,
    PortfolioSnapshot,
    AccountSnapshot,
    Amortization,
    RentalExpense,
    Lease,
    Property,
    Payroll,
    Employer,
    SavingsGoal,
    Asset,
    Account,
    ChangeRecord,
)


def _wipe_user_data(user):
    """Delete everything a backup restores, so the import replaces the data instead of merging.

    Settings are overwritten by the backup and API tokens are credentials, not data: both stay.
    """
    for model in _RESTORED_MODELS:
        model.objects.filter(owner=user).delete()
    UserAvatar.objects.filter(user=user).delete()


class BackupExportView(APIView):
    def get(self, request):
        user = request.user
        payload = {
            "version": "1.0",
            "exported_at": datetime.now(UTC).isoformat(),
            "settings": BackupSettingsSerializer(Settings.load(user)).data,
            "assets": BackupAssetSerializer(Asset.objects.filter(owner=user), many=True).data,
            "accounts": BackupAccountSerializer(Account.objects.filter(owner=user), many=True).data,
            "account_snapshots": BackupAccountSnapshotSerializer(
                AccountSnapshot.objects.filter(owner=user).select_related("account"), many=True
            ).data,
            "portfolio_snapshots": BackupPortfolioSnapshotSerializer(
                PortfolioSnapshot.objects.filter(owner=user), many=True
            ).data,
            "transactions": BackupTransactionSerializer(Transaction.objects.filter(owner=user), many=True).data,
            "stock_splits": BackupStockSplitSerializer(StockSplit.objects.filter(owner=user), many=True).data,
            "dividends": BackupDividendSerializer(Dividend.objects.filter(owner=user), many=True).data,
            "dividend_suggestions": BackupDividendSuggestionSerializer(
                DividendSuggestion.objects.filter(owner=user), many=True
            ).data,
            "interests": BackupInterestSerializer(Interest.objects.filter(owner=user), many=True).data,
            "other_incomes": BackupOtherIncomeSerializer(OtherIncome.objects.filter(owner=user), many=True).data,
            "employers": BackupEmployerSerializer(Employer.objects.filter(owner=user), many=True).data,
            "payrolls": BackupPayrollSerializer(Payroll.objects.filter(owner=user), many=True).data,
            "savings_goals": BackupSavingsGoalSerializer(SavingsGoal.objects.filter(owner=user), many=True).data,
            "properties": BackupPropertySerializer(Property.objects.filter(owner=user), many=True).data,
            "amortizations": BackupAmortizationSerializer(
                Amortization.objects.filter(owner=user).select_related("property"), many=True
            ).data,
            "leases": BackupLeaseSerializer(Lease.objects.filter(owner=user), many=True).data,
            "rental_expenses": BackupRentalExpenseSerializer(RentalExpense.objects.filter(owner=user), many=True).data,
            "change_history": BackupChangeRecordSerializer(ChangeRecord.objects.filter(owner=user), many=True).data,
            "avatar": _export_avatar(user),
        }
        content = json.dumps(payload, indent=2, default=str)
        filename = datetime.now(UTC).strftime("fintrack-backup-%Y%m%d-%H%M%S.json")
        response = HttpResponse(content, content_type="application/json")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class BackupImportView(APIView):
    parser_classes = [MultiPartParser]

    MAX_BACKUP_SIZE = 50 * 1024 * 1024  # 50 MB

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response({"detail": "No file provided"}, status=status.HTTP_400_BAD_REQUEST)

        if file.size and file.size > self.MAX_BACKUP_SIZE:
            return Response(
                {"detail": "File too large. Maximum size is 50 MB."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            payload = json.loads(file.read())
        except (json.JSONDecodeError, UnicodeDecodeError):
            return Response({"detail": "Invalid JSON file"}, status=status.HTTP_400_BAD_REQUEST)

        if not isinstance(payload, dict) or "version" not in payload:
            return Response({"detail": "Invalid backup format"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        counts = {
            "assets": 0,
            "accounts": 0,
            "account_snapshots": 0,
            "portfolio_snapshots": 0,
            "transactions": 0,
            "stock_splits": 0,
            "dividends": 0,
            "dividend_suggestions": 0,
            "interests": 0,
            "other_incomes": 0,
            "employers": 0,
            "payrolls": 0,
            "savings_goals": 0,
            "properties": 0,
            "amortizations": 0,
            "leases": 0,
            "rental_expenses": 0,
            "change_history": 0,
            "settings": False,
            "avatar": False,
        }

        def to_defaults(item, fk_fields=(), exclude=()):
            skip = {"id"} | set(exclude)
            result = {}
            for k, v in item.items():
                if k in skip:
                    continue
                result[f"{k}_id" if k in fk_fields else k] = v
            return result

        try:
            # One transaction: if anything fails, the wipe is rolled back and the current data stays
            with db_transaction.atomic():
                _wipe_user_data(user)

                if "settings" in payload:
                    settings_obj = Settings.load(user)
                    restored = dict(payload["settings"])
                    # Older backups may carry any value; the setting (display only) now goes up to 8
                    if isinstance(restored.get("rounding_qty"), int) and restored["rounding_qty"] > 8:
                        restored["rounding_qty"] = 8
                    ser = SettingsSerializer(settings_obj, data=restored, partial=True)
                    if ser.is_valid(raise_exception=True):
                        ser.save()
                        counts["settings"] = True

                for item in payload.get("assets", []):
                    Asset.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item),
                    )
                    counts["assets"] += 1

                for item in payload.get("accounts", []):
                    Account.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item),
                    )
                    counts["accounts"] += 1

                for item in payload.get("account_snapshots", []):
                    AccountSnapshot.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("account",)),
                    )
                    counts["account_snapshots"] += 1

                for item in payload.get("portfolio_snapshots", []):
                    PortfolioSnapshot.objects.update_or_create(
                        batch_id=item["batch_id"],
                        owner=user,
                        defaults=to_defaults(item, exclude=("batch_id",)),
                    )
                    counts["portfolio_snapshots"] += 1

                for item in payload.get("transactions", []):
                    # When it was recorded: the RV chart adds a same-day sale only to later snapshots.
                    # auto_now_add would stamp the import time, so it is set afterwards.
                    created_at = item.pop("created_at", None)
                    tx, _ = Transaction.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("asset", "account")),
                    )
                    if created_at:
                        Transaction.objects.filter(pk=tx.pk).update(created_at=created_at)
                    counts["transactions"] += 1

                for item in payload.get("stock_splits", []):
                    StockSplit.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("asset",)),
                    )
                    counts["stock_splits"] += 1

                for item in payload.get("dividends", []):
                    item.pop("withholding_rate", None)
                    Dividend.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("asset",)),
                    )
                    counts["dividends"] += 1

                for item in payload.get("dividend_suggestions", []):
                    DividendSuggestion.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("asset", "dividend")),
                    )
                    counts["dividend_suggestions"] += 1

                for item in payload.get("interests", []):
                    # Backward compat: old backups have "date" instead of "date_start"/"date_end"
                    if "date" in item and "date_start" not in item:
                        item["date_start"] = item.pop("date")
                        item["date_end"] = item["date_start"]
                    # Remove fields that no longer exist
                    item.pop("annual_rate", None)
                    Interest.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("account",)),
                    )
                    counts["interests"] += 1

                income_leases = {}
                for item in payload.get("other_incomes", []):
                    item.pop("declared", None)  # v2.19.0 backups
                    # Linked after leases are restored (they need the properties, restored later)
                    income_leases[item["id"]] = item.pop("lease", None)
                    OtherIncome.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("account",)),
                    )
                    counts["other_incomes"] += 1

                for item in payload.get("employers", []):
                    Employer.objects.update_or_create(id=item["id"], owner=user, defaults=to_defaults(item))
                    counts["employers"] += 1

                for item in payload.get("payrolls", []):
                    Payroll.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("employer",)),
                    )
                    counts["payrolls"] += 1

                for item in payload.get("savings_goals", []):
                    SavingsGoal.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item),
                    )
                    counts["savings_goals"] += 1

                for item in payload.get("properties", []):
                    Property.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item),
                    )
                    counts["properties"] += 1

                for item in payload.get("amortizations", []):
                    Amortization.objects.update_or_create(
                        id=item["id"],
                        owner=user,
                        defaults=to_defaults(item, fk_fields=("property",)),
                    )
                    counts["amortizations"] += 1

                for item in payload.get("leases", []):
                    Lease.objects.update_or_create(
                        id=item["id"], owner=user, defaults=to_defaults(item, fk_fields=("property",))
                    )
                    counts["leases"] += 1

                for item in payload.get("rental_expenses", []):
                    RentalExpense.objects.update_or_create(
                        id=item["id"], owner=user, defaults=to_defaults(item, fk_fields=("property",))
                    )
                    counts["rental_expenses"] += 1

                for income_id, lease_id in income_leases.items():
                    if lease_id:
                        OtherIncome.objects.filter(id=income_id, owner=user).update(lease_id=lease_id)

                for item in payload.get("change_history", []):
                    ChangeRecord.objects.update_or_create(id=item["id"], owner=user, defaults=to_defaults(item))
                    counts["change_history"] += 1

                avatar = payload.get("avatar")
                if avatar:
                    ser = AvatarSerializer(data={"image": f"data:{avatar['content_type']};base64,{avatar['data']}"})
                    ser.is_valid(raise_exception=True)
                    UserAvatar.objects.update_or_create(user=user, defaults=ser.validated_data["image"])
                    counts["avatar"] = True

        except Exception:
            return Response(
                {"detail": "Import failed. Check file format and try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invalidate_user_cache(user.pk, *FINANCIAL_NAMESPACES, NS_SETTINGS)
        return Response({"counts": counts})

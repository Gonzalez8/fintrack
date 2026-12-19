import math
from decimal import Decimal, InvalidOperation

from django.core.cache import cache as django_cache
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.cache import FINANCIAL_NAMESPACES, invalidate_user_cache
from apps.core.history import record_snapshot, record_update
from apps.core.mixins import OwnedByUserMixin

from .models import Account, AccountSnapshot, Asset, Settings
from .serializers import (
    AccountSerializer,
    AccountSnapshotSerializer,
    AssetSerializer,
    BulkSnapshotSerializer,
    SettingsSerializer,
)


class AssetViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Asset.objects.all()
    serializer_class = AssetSerializer
    search_fields = ["name", "ticker"]
    filterset_fields = ["type", "issuer_country", "price_status"]
    ordering_fields = ["name", "ticker", "type"]

    def destroy(self, request, *args, **kwargs):
        from django.db.models import ProtectedError

        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "Cannot delete this asset because it has associated transactions or dividends."},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=["get"], url_path="position-history")
    def position_history(self, request, pk=None):
        """Operations and splits of this asset with the shares held after each one."""
        from apps.portfolio.services import position_history

        return Response(position_history(request.user, self.get_object()))

    @action(detail=True, methods=["get"], url_path="price-history")
    def price_history(self, request, pk=None):
        import yfinance as yf

        asset = self.get_object()
        if not asset.ticker:
            return Response({"detail": "This asset has no ticker."}, status=status.HTTP_400_BAD_REQUEST)

        period = request.query_params.get("period", "1y")
        if period not in {"1mo", "3mo", "6mo", "1y", "2y", "5y", "max"}:
            period = "1y"

        # Cache yfinance results for 1 hour
        cache_key = f"ft:price_hist:{asset.ticker}:{period}"
        cached = django_cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        try:
            hist = yf.Ticker(asset.ticker).history(period=period)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_502_BAD_GATEWAY)

        data = []
        for date, row in hist.iterrows():
            close = float(row["Close"])
            # Yahoo sometimes returns a day without prices (NaN), usually the last one on Xetra ETFs; NaN is not
            # valid JSON, so the whole response failed and the chart stayed empty. Skip days without a close and
            # fall back to the close for a missing open/high/low.
            if not math.isfinite(close):
                continue
            bar = {"time": date.strftime("%Y-%m-%d")}
            for key, col in (("open", "Open"), ("high", "High"), ("low", "Low")):
                value = float(row[col])
                bar[key] = round(value if math.isfinite(value) else close, 6)
            bar["close"] = round(close, 6)
            data.append(bar)
        django_cache.set(cache_key, data, 3600)
        return Response(data)

    @action(detail=True, methods=["post"], url_path="set-price")
    def set_price(self, request, pk=None):
        asset = self.get_object()
        if asset.price_mode != Asset.PriceMode.MANUAL:
            return Response(
                {"detail": "Asset is not in manual price mode."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        price_raw = request.data.get("price")
        if price_raw is None:
            return Response(
                {"detail": "The 'price' field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            price = Decimal(str(price_raw))
        except (InvalidOperation, ValueError):
            return Response(
                {"detail": "Invalid price."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        now = timezone.now()
        asset.current_price = price
        asset.price_source = Asset.PriceSource.MANUAL
        asset.price_status = Asset.PriceStatus.OK
        asset.price_updated_at = now
        asset.price_date = None
        asset.save(
            update_fields=[
                "current_price",
                "price_source",
                "price_status",
                "price_updated_at",
                "price_date",
                "updated_at",
            ]
        )
        invalidate_user_cache(request.user.pk, *FINANCIAL_NAMESPACES)
        return Response(AssetSerializer(asset).data)


class UpdatePricesView(APIView):
    def post(self, request):
        from apps.assets.tasks import update_prices_task

        task = update_prices_task.delay(request.user.pk)
        return Response({"task_id": task.id, "status": "queued"}, status=status.HTTP_202_ACCEPTED)


class AccountViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Account.objects.all()
    serializer_class = AccountSerializer

    def destroy(self, request, *args, **kwargs):
        from django.db.models import ProtectedError

        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "Cannot delete this account because it has associated transactions or interests."},
                status=status.HTTP_400_BAD_REQUEST,
            )


def _snapshot_defaults(data):
    """Fields written when recording a snapshot. Without a note, re-recording a date keeps the note it had."""
    defaults = {"balance": data["balance"]}
    if "note" in data:
        defaults["note"] = data["note"]
    return defaults


def _record_snapshot(request, account_id, date, data):
    """Create or overwrite the account's snapshot of that date, logging an overwrite in the change history."""
    existing = AccountSnapshot.objects.filter(account_id=account_id, date=date, owner=request.user).first()
    before = record_snapshot(existing) if existing else None
    snapshot, _ = AccountSnapshot.objects.update_or_create(
        account_id=account_id, date=date, owner=request.user, defaults=_snapshot_defaults(data)
    )
    snapshot._sync_account_balance()
    if before is not None:
        record_update(request, snapshot, before)
    return snapshot


def _sync_balance(account_id):
    """Account balance = its latest snapshot (0 without any)."""
    latest = AccountSnapshot.objects.filter(account_id=account_id).order_by("-date").first()
    Account.objects.filter(pk=account_id).update(balance=latest.balance if latest else 0)


class AccountSnapshotViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = AccountSnapshot.objects.select_related("account").all()
    serializer_class = AccountSnapshotSerializer
    filterset_fields = ["account"]
    change_history = True

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = _record_snapshot(self.request, data["account"].id, data["date"], data)
        self._invalidate()

    def perform_update(self, serializer):
        # Saving syncs the balance of the snapshot's account; moving it to another account (or another date) must
        # also leave the balance of the old one at its own latest snapshot
        old_account_id = serializer.instance.account_id
        super().perform_update(serializer)
        _sync_balance(serializer.instance.account_id)
        if old_account_id != serializer.instance.account_id:
            _sync_balance(old_account_id)
        self._invalidate()


class BulkSnapshotView(APIView):
    def post(self, request):
        serializer = BulkSnapshotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        date = serializer.validated_data["date"]

        item_account_ids = [item["account"] for item in serializer.validated_data["snapshots"]]
        valid_ids = set(
            Account.objects.filter(owner=request.user, id__in=item_account_ids).values_list("id", flat=True)
        )
        invalid = [str(aid) for aid in item_account_ids if aid not in valid_ids]
        if invalid:
            return Response(
                {"detail": f"Accounts not found: {', '.join(invalid)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = []
        for item in serializer.validated_data["snapshots"]:
            snapshot = _record_snapshot(request, item["account"], date, item)
            results.append(AccountSnapshotSerializer(snapshot).data)
        invalidate_user_cache(request.user.pk, *FINANCIAL_NAMESPACES)
        return Response(results, status=status.HTTP_201_CREATED)


class SettingsView(RetrieveUpdateAPIView):
    serializer_class = SettingsSerializer

    def get_object(self):
        return Settings.load(self.request.user)

    def perform_update(self, serializer):
        from apps.core.cache import NS_SETTINGS

        super().perform_update(serializer)
        invalidate_user_cache(self.request.user.pk, NS_SETTINGS, *FINANCIAL_NAMESPACES)


_APP_TABLE_PREFIXES = ("assets_", "transactions_", "portfolio_", "reports_", "importer_", "core_")


class StorageInfoView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT relname, pg_total_relation_size(quote_ident(relname))
                FROM pg_stat_user_tables
                ORDER BY 2 DESC
            """)
            rows = cursor.fetchall()
        tables = [
            {"table": row[0], "size_mb": round(row[1] / (1024 * 1024), 3)}
            for row in rows
            if row[0].startswith(_APP_TABLE_PREFIXES)
        ]
        total_mb = round(sum(t["size_mb"] for t in tables), 3)
        return Response({"total_mb": total_mb, "tables": tables})

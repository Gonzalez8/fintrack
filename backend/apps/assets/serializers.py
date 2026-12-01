from rest_framework import serializers

from .models import Account, AccountSnapshot, Asset, Settings


class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = [
            "id",
            "name",
            "ticker",
            "isin",
            "type",
            "currency",
            "current_price",
            "price_mode",
            "issuer_country",
            "domicile_country",
            "withholding_country",
            "price_source",
            "price_status",
            "price_updated_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "current_price",
            "price_status",
            "price_updated_at",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        # The (owner, ticker) and (owner, isin) constraints would otherwise surface as a 500
        request = self.context.get("request")
        if request is not None:
            others = Asset.objects.filter(owner=request.user)
            if self.instance is not None:
                others = others.exclude(pk=self.instance.pk)
            for field in ("ticker", "isin"):
                value = attrs.get(field)
                if value and others.filter(**{f"{field}__iexact": value}).exists():
                    raise serializers.ValidationError({field: f"Another asset already uses the {field} {value}."})
        return attrs


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "name", "type", "currency", "balance", "created_at", "updated_at"]
        read_only_fields = ["id", "balance", "created_at", "updated_at"]


class AccountSnapshotSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = AccountSnapshot
        fields = ["id", "account", "account_name", "date", "balance", "note", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_account(self, value):
        request = self.context.get("request")
        if request and hasattr(value, "owner") and value.owner != request.user:
            raise serializers.ValidationError("Invalid account.")
        return value


class BulkSnapshotItemSerializer(serializers.Serializer):
    account = serializers.UUIDField()
    balance = serializers.DecimalField(max_digits=20, decimal_places=2)
    # Optional: when omitted, a snapshot already recorded on that date keeps its note
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)


class BulkSnapshotSerializer(serializers.Serializer):
    date = serializers.DateField()
    snapshots = BulkSnapshotItemSerializer(many=True)


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Settings
        fields = [
            "base_currency",
            "cost_basis_method",
            "fiscal_cost_method",
            "gift_cost_mode",
            "rounding_money",
            "rounding_qty",
            "price_update_interval",
            "default_price_source",
            "snapshot_frequency",
            "data_retention_days",
            "purge_portfolio_snapshots",
            "tax_treaty_limits",
            "tax_country",
            "mcp_backend_url",
        ]

    def validate_mcp_backend_url(self, value):
        value = (value or "").strip().rstrip("/")
        if value and not value.startswith(("http://", "https://")):
            raise serializers.ValidationError("Must start with http:// or https://.")
        return value

    def validate_tax_country(self, value):
        if not value:
            return "ES"
        normalized = value.strip().upper()
        if len(normalized) != 2 or not normalized.isalpha():
            raise serializers.ValidationError("tax_country must be an ISO 3166-1 alpha-2 code (2 letters).")
        return normalized

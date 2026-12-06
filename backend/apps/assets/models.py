from django.conf import settings as django_settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.core.models import UserOwnedModel


class Asset(UserOwnedModel):
    class AssetType(models.TextChoices):
        STOCK = "STOCK", "Stock"
        ETF = "ETF", "ETF"
        FUND = "FUND", "Fund"
        CRYPTO = "CRYPTO", "Crypto"

    class PriceMode(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        AUTO = "AUTO", "Auto"

    class PriceSource(models.TextChoices):
        YAHOO = "YAHOO", "Yahoo Finance"
        MANUAL = "MANUAL", "Manual"

    class PriceStatus(models.TextChoices):
        OK = "OK", "OK"
        ERROR = "ERROR", "Error"
        NO_TICKER = "NO_TICKER", "No ticker"

    name = models.CharField(max_length=200)
    ticker = models.CharField(max_length=20, null=True, blank=True)
    isin = models.CharField(max_length=12, null=True, blank=True)
    type = models.CharField(max_length=10, choices=AssetType.choices, default=AssetType.STOCK)
    currency = models.CharField(max_length=3, default="EUR")
    current_price = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    price_mode = models.CharField(max_length=10, choices=PriceMode.choices, default=PriceMode.MANUAL)
    issuer_country = models.CharField(max_length=2, null=True, blank=True)
    domicile_country = models.CharField(max_length=2, null=True, blank=True)
    withholding_country = models.CharField(max_length=2, null=True, blank=True)
    price_source = models.CharField(max_length=10, choices=PriceSource.choices, default=PriceSource.YAHOO)
    price_status = models.CharField(max_length=10, choices=PriceStatus.choices, null=True, blank=True)
    price_updated_at = models.DateTimeField(null=True, blank=True)
    # Market day of the Yahoo bar behind current_price (None for manual prices).
    price_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "ticker"], name="unique_asset_owner_ticker"),
            models.UniqueConstraint(fields=["owner", "isin"], name="unique_asset_owner_isin"),
        ]
        indexes = [
            models.Index(fields=["owner", "type"], name="idx_asset_owner_type"),
            models.Index(fields=["owner", "price_status"], name="idx_asset_owner_pstatus"),
        ]

    def save(self, *args, **kwargs):
        if self.isin and not self.issuer_country:
            self.issuer_country = self.isin[:2].upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.ticker or 'N/A'})"


class Account(UserOwnedModel):
    class AccountType(models.TextChoices):
        OPERATIVA = "OPERATIVA", "Operativa"
        AHORRO = "AHORRO", "Ahorro"
        INVERSION = "INVERSION", "Inversion"
        DEPOSITOS = "DEPOSITOS", "Depositos"
        ALTERNATIVOS = "ALTERNATIVOS", "Alternativos"

    name = models.CharField(max_length=200)
    type = models.CharField(max_length=15, choices=AccountType.choices, default=AccountType.OPERATIVA)
    currency = models.CharField(max_length=3, default="EUR")
    balance = models.DecimalField(max_digits=20, decimal_places=2, default=0)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_account_owner_name"),
        ]

    def __str__(self):
        return self.name


class AccountSnapshot(UserOwnedModel):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="snapshots")
    date = models.DateField()
    balance = models.DecimalField(max_digits=20, decimal_places=2)
    note = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["account", "date"], name="unique_snapshot_account_date"),
        ]
        indexes = [
            models.Index(fields=["owner", "date"], name="idx_accsnapshot_owner_date"),
            models.Index(fields=["account", "-date"], name="idx_accsnapshot_acc_date"),
        ]

    def __str__(self):
        return f"{self.account.name} @ {self.date}: {self.balance}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._sync_account_balance()

    def _sync_account_balance(self):
        latest = AccountSnapshot.objects.filter(account=self.account).order_by("-date").first()
        if latest:
            Account.objects.filter(pk=self.account_id).update(balance=latest.balance)


@receiver(post_delete, sender=AccountSnapshot)
def sync_account_balance_on_delete(sender, instance, **kwargs):
    latest = AccountSnapshot.objects.filter(account_id=instance.account_id).order_by("-date").first()
    Account.objects.filter(pk=instance.account_id).update(balance=latest.balance if latest else 0)


class PortfolioSnapshot(models.Model):
    owner = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assets_portfoliosnapshot_set",
    )
    captured_at = models.DateTimeField(db_index=True)
    batch_id = models.UUIDField(db_index=True)
    total_market_value = models.DecimalField(max_digits=20, decimal_places=2)
    total_cost = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    total_unrealized_pnl = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        ordering = ["-captured_at"]

    def __str__(self):
        return f"Portfolio @ {self.captured_at}: {self.total_market_value}"


class Settings(models.Model):
    class CostBasisMethod(models.TextChoices):
        FIFO = "FIFO", "First In, First Out"
        LIFO = "LIFO", "Last In, First Out"
        WAC = "WAC", "Weighted Average Cost"

    class GiftCostMode(models.TextChoices):
        ZERO = "ZERO", "Zero cost"
        MARKET = "MARKET", "Market price"

    user = models.OneToOneField(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="fintrack_settings",
    )
    base_currency = models.CharField(max_length=3, default="EUR")
    cost_basis_method = models.CharField(max_length=10, choices=CostBasisMethod.choices, default=CostBasisMethod.FIFO)
    fiscal_cost_method = models.CharField(max_length=10, choices=CostBasisMethod.choices, default=CostBasisMethod.FIFO)
    gift_cost_mode = models.CharField(max_length=10, choices=GiftCostMode.choices, default=GiftCostMode.ZERO)
    rounding_money = models.PositiveSmallIntegerField(default=2)
    rounding_qty = models.PositiveSmallIntegerField(
        default=8,
        validators=[MaxValueValidator(8)],
        help_text="Maximum decimals the web shows for quantities. Display only: never rounds stored or computed values.",
    )
    price_update_interval = models.PositiveIntegerField(
        default=0,
        help_text="Auto-update interval in minutes. 0 = disabled (manual only).",
    )
    default_price_source = models.CharField(
        max_length=10,
        choices=[("YAHOO", "Yahoo Finance"), ("MANUAL", "Manual")],
        default="YAHOO",
    )
    snapshot_frequency = models.PositiveIntegerField(
        default=1440,
        help_text="Snapshot frequency in minutes. 0 = disabled. Default 1440 (daily).",
    )
    data_retention_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        default=None,
        help_text="Delete data older than this many days. Null = never delete.",
    )
    purge_portfolio_snapshots = models.BooleanField(default=True)
    tax_treaty_limits = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Mapping of ISO country code to bilateral tax treaty rate (as string Decimal). "
            'Example: {"US": "0.15", "CH": "0.15"}. '
            "Used to cap the foreign withholding tax deductible per country in the "
            "double-taxation block. Missing countries fall back to 0.15 (15%)."
        ),
    )
    tax_country = models.CharField(
        max_length=2,
        default="ES",
        help_text=(
            "User's country of fiscal residence (ISO 3166-1 alpha-2). "
            "Drives which tax-declaration adapter is shown. "
            "Currently only 'ES' has a Modo Renta adapter; other countries hide the tab."
        ),
    )
    mcp_backend_url = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text=(
            "Backend URL the MCP server calls from the user's computer (e.g. the reverse-proxy host). "
            "Empty: the app suggests the web host on port 8001."
        ),
    )

    class Meta:
        verbose_name_plural = "settings"

    @classmethod
    def load(cls, user):
        from apps.core.cache import NS_SETTINGS, get_user_cache, set_user_cache

        cached = get_user_cache(user.pk, NS_SETTINGS)
        if cached is not None:
            return cached
        obj, _ = cls.objects.get_or_create(user=user)
        set_user_cache(user.pk, NS_SETTINGS, obj, timeout=3600)
        return obj

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from apps.core.cache import NS_SETTINGS, invalidate_user_cache

        invalidate_user_cache(self.user_id, NS_SETTINGS)

    def __str__(self):
        return f"Settings ({self.user})"

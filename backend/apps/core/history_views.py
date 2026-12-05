import django_filters
from rest_framework import serializers, viewsets

from .mixins import OwnedByUserMixin
from .models import ChangeRecord


class ChangeRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChangeRecord
        fields = ["id", "model", "object_id", "action", "source", "token_name", "changed_at", "changes"]


class ChangeRecordFilter(django_filters.FilterSet):
    since = django_filters.DateFilter(field_name="changed_at", lookup_expr="date__gte")
    until = django_filters.DateFilter(field_name="changed_at", lookup_expr="date__lte")

    class Meta:
        model = ChangeRecord
        fields = ["model", "object_id", "action", "source", "since", "until"]


class ChangeRecordViewSet(OwnedByUserMixin, viewsets.ReadOnlyModelViewSet):
    """Edits and deletions of the user's financial records, newest first (read only; no screen in the app)."""

    queryset = ChangeRecord.objects.all()
    serializer_class = ChangeRecordSerializer
    filterset_class = ChangeRecordFilter
    invalidates_financial_cache = False

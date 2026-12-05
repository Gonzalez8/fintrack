from apps.core.cache import FINANCIAL_NAMESPACES, invalidate_user_cache
from apps.core.history import record_delete, record_snapshot, record_update


class OwnedByUserMixin:
    """
    ViewSet mixin that automatically filters querysets to the authenticated user
    and injects owner on creation. Must be listed BEFORE ModelViewSet in MRO.

    Automatically invalidates financial caches on create/update/delete, and with ``change_history = True`` logs
    every update and deletion in ``ChangeRecord`` (web or API token).
    """

    # Subclasses can set this to False to skip cache invalidation
    invalidates_financial_cache = True
    # Subclasses holding financial records set this to log their edits and deletions
    change_history = False

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)

    def _invalidate(self):
        if self.invalidates_financial_cache:
            invalidate_user_cache(self.request.user.pk, *FINANCIAL_NAMESPACES)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
        self._invalidate()

    def perform_update(self, serializer):
        before = record_snapshot(serializer.instance) if self.change_history else None
        super().perform_update(serializer)
        if self.change_history:
            record_update(self.request, serializer.instance, before)
        self._invalidate()

    def perform_destroy(self, instance):
        if self.change_history:
            record_delete(self.request, instance)
        super().perform_destroy(instance)
        self._invalidate()

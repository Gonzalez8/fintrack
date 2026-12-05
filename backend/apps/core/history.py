"""Change history of financial records (``ChangeRecord``).

``record_update``/``record_delete`` are called by ``OwnedByUserMixin`` (views with ``change_history = True``) and by
the few views that overwrite records outside it (snapshot ``update_or_create``, payroll bulk delete). Restoring a
backup and the MCP's previews do not go through them.
"""

import json
from datetime import timedelta

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from .models import ApiToken, ChangeRecord

_SKIPPED_FIELDS = {"id", "owner", "created_at", "updated_at"}


def record_snapshot(instance):
    """The record's own fields as JSON values (foreign keys as ids, decimals as strings)."""
    values = {
        field.name: getattr(instance, field.attname)
        for field in instance._meta.concrete_fields
        if field.name not in _SKIPPED_FIELDS
    }
    return json.loads(json.dumps(values, cls=DjangoJSONEncoder))


def _source(request):
    token = getattr(request, "auth", None)
    if isinstance(token, ApiToken):
        return ChangeRecord.Source.MCP, token.name
    return ChangeRecord.Source.WEB, ""


def _record(request, instance, action, changes):
    source, token_name = _source(request)
    return ChangeRecord.objects.create(
        owner=request.user,
        model=instance._meta.label,
        object_id=str(instance.pk),
        action=action,
        source=source,
        token_name=token_name,
        changes=changes,
    )


def record_update(request, instance, before):
    """Log the fields that changed since ``before`` (a ``record_snapshot``); nothing if none did."""
    after = record_snapshot(instance)
    changes = {name: [before.get(name), value] for name, value in after.items() if before.get(name) != value}
    if changes:
        return _record(request, instance, ChangeRecord.Action.UPDATE, changes)
    return None


def record_delete(request, instance):
    """Log a deletion with the whole record, before it is deleted."""
    return _record(request, instance, ChangeRecord.Action.DELETE, record_snapshot(instance))


def purge_change_history(days=None):
    """Delete change records older than ``days`` (default ``CHANGE_HISTORY_RETENTION_DAYS``; 0 keeps them all)."""
    days = settings.CHANGE_HISTORY_RETENTION_DAYS if days is None else days
    if days <= 0:
        return 0
    deleted, _ = ChangeRecord.objects.filter(changed_at__lt=timezone.now() - timedelta(days=days)).delete()
    return deleted

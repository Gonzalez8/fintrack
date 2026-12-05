import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def purge_change_history_task() -> int:
    """Delete change records older than CHANGE_HISTORY_RETENTION_DAYS (daily)."""
    from apps.core.history import purge_change_history

    deleted = purge_change_history()
    if deleted:
        logger.info("purge_change_history_task: %s change records deleted", deleted)
    return deleted

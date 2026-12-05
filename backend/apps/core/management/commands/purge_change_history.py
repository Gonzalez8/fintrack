from django.conf import settings
from django.core.management.base import BaseCommand

from apps.core.history import purge_change_history


class Command(BaseCommand):
    help = "Delete change records older than CHANGE_HISTORY_RETENTION_DAYS (or --days)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=None, help="Keep this many days instead of the setting.")

    def handle(self, *args, days=None, **options):
        days = settings.CHANGE_HISTORY_RETENTION_DAYS if days is None else days
        deleted = purge_change_history(days)
        self.stdout.write(
            f"{deleted} change records older than {days} days deleted."
            if days > 0
            else "Retention is 0: nothing deleted."
        )

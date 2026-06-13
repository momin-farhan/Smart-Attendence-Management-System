from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    from .role_utils import ensure_role_groups

    ensure_role_groups()


class AttendanceConfig(AppConfig):
    name = 'attendance'

    def ready(self):
        post_migrate.connect(create_role_groups, sender=self, dispatch_uid="attendance.create_role_groups")

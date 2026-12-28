from django.apps import AppConfig


class AuditConfig(AppConfig):
    name = 'audit'
    verbose_name = 'لاگ ممیزی'

    def ready(self):
        from django.db.models.signals import post_save, pre_save
        from academics.models import Attendance, Score
        from . import signals
        for m in (Score, Attendance):
            pre_save.connect(signals.capture_old, sender=m, dispatch_uid=f'audit_pre_{m.__name__}')
            post_save.connect(signals.log_save, sender=m, dispatch_uid=f'audit_post_{m.__name__}')

from .middleware import get_current_user
from .models import AuditLog

FIELDS = {'Score': ['value'], 'Attendance': ['status']}


def _snap(obj, fields):
    return {f: str(getattr(obj, f)) for f in fields}


def capture_old(sender, instance, **kwargs):
    old = sender._base_manager.filter(pk=instance.pk).first() if instance.pk else None
    instance._audit_old = _snap(old, FIELDS[sender.__name__]) if old else None


def log_save(sender, instance, created, **kwargs):
    new = _snap(instance, FIELDS[sender.__name__])
    old = getattr(instance, '_audit_old', None)
    if not created and old == new:
        return
    AuditLog.objects.create(user=get_current_user(), action='create' if created else 'update',
                            model_name=sender.__name__, object_id=str(instance.pk),
                            object_repr=str(instance)[:200], changes={'old': old, 'new': new})

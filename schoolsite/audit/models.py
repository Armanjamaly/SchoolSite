from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+', verbose_name='کاربر')
    action = models.CharField('عملیات', max_length=10)
    model_name = models.CharField('مدل', max_length=40, db_index=True)
    object_id = models.CharField(max_length=40)
    object_repr = models.CharField('شیء', max_length=200)
    changes = models.JSONField('تغییرات', default=dict)
    created = models.DateTimeField('زمان', auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'رکورد ممیزی', 'لاگ ممیزی'

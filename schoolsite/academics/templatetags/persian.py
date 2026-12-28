from datetime import date, datetime
import jdatetime
from django import template
from django.utils import timezone

register = template.Library()
FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


@register.filter
def fa(v):
    return '' if v is None else str(v).translate(FA)


@register.filter
def jdate(v, fmt='%Y/%m/%d'):
    if not v:
        return ''
    if isinstance(v, datetime):
        v = timezone.localtime(v).date() if timezone.is_aware(v) else v.date()
    return jdatetime.date.fromgregorian(date=v).strftime(fmt).translate(FA)


@register.filter
def jdt(v):
    if not v:
        return ''
    v = timezone.localtime(v) if timezone.is_aware(v) else v
    return (jdatetime.date.fromgregorian(date=v.date()).strftime('%Y/%m/%d') + ' ' + v.strftime('%H:%M')).translate(FA)

from django.conf import settings


def school(request):
    return {'SCHOOL': {'name': settings.SCHOOL_NAME, 'address': settings.SCHOOL_ADDRESS, 'phone': settings.SCHOOL_PHONE,
                       'email': settings.SCHOOL_EMAIL, 'map': settings.SCHOOL_MAP_EMBED}}

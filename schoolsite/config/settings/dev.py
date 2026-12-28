from .base import *  # noqa
DEBUG = True
ALLOWED_HOSTS = ['*']
CELERY_TASK_ALWAYS_EAGER = True
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

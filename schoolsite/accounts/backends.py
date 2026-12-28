from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q
from .utils import to_ascii


class MultiFieldBackend(ModelBackend):
    """ورود با نام کاربری، کد دانش‌آموزی، کد ملی دانش‌آموز یا شمارهٔ همراه والد."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        U = get_user_model()
        ident = to_ascii(username).strip()
        user = U.objects.filter(
            Q(username__iexact=ident) | Q(phone=ident) |
            Q(student_profile__student_code=ident) | Q(student_profile__national_id=ident)
        ).distinct().first()
        if user is None:
            U().set_password(password)  # زمان پاسخ یکسان
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

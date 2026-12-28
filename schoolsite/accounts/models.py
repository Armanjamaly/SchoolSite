from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class AppUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault('role', 'principal')
        extra.setdefault('must_change_password', False)
        return super().create_superuser(username, email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', 'دانش‌آموز'
        PARENT = 'parent', 'والد'
        TEACHER = 'teacher', 'معلم'
        COUNSELOR = 'counselor', 'مشاور'
        PRINCIPAL = 'principal', 'مدیر'

    role = models.CharField('نقش', max_length=12, choices=Role.choices, default=Role.STUDENT)
    phone = models.CharField('تلفن همراه', max_length=15, blank=True, db_index=True)
    must_change_password = models.BooleanField('نیاز به تغییر گذرواژه', default=True)
    objects = AppUserManager()

    class Meta:
        verbose_name = 'کاربر'
        verbose_name_plural = 'کاربران'

    def get_full_name(self):
        return super().get_full_name().strip() or self.username


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    student_code = models.CharField('کد دانش‌آموزی', max_length=20, unique=True)
    national_id = models.CharField('کد ملی', max_length=10, blank=True, db_index=True)

    class Meta:
        verbose_name = 'دانش‌آموز'
        verbose_name_plural = 'دانش‌آموزان'

    @property
    def classroom(self):
        if not hasattr(self, '_classroom'):
            e = self.enrollments.filter(is_active=True).select_related('classroom').first()
            self._classroom = e.classroom if e else None
        return self._classroom

    def __str__(self):
        return self.user.get_full_name()


class ParentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='parent_profile')
    children = models.ManyToManyField(StudentProfile, related_name='parents', blank=True, verbose_name='فرزندان')

    class Meta:
        verbose_name = 'والد'
        verbose_name_plural = 'والدین'

    def __str__(self):
        return self.user.get_full_name()


class TeacherProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher_profile')
    bio = models.TextField('معرفی', blank=True)

    class Meta:
        verbose_name = 'معلم'
        verbose_name_plural = 'معلمان'

    def __str__(self):
        return self.user.get_full_name()


class CounselorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='counselor_profile')
    students = models.ManyToManyField(StudentProfile, related_name='counselors', blank=True, verbose_name='دانش‌آموزان تحت مشاوره')

    class Meta:
        verbose_name = 'مشاور'
        verbose_name_plural = 'مشاوران'

    def __str__(self):
        return self.user.get_full_name()

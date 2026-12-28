from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

GRADES = [(10, 'دهم'), (11, 'یازدهم'), (12, 'دوازدهم')]
FIELDS = [('math', 'ریاضی فیزیک'), ('science', 'علوم تجربی'), ('humanities', 'علوم انسانی'), ('vocational', 'فنی‌وحرفه‌ای')]
WEEKDAYS = [(0, 'شنبه'), (1, 'یکشنبه'), (2, 'دوشنبه'), (3, 'سه‌شنبه'), (4, 'چهارشنبه'), (5, 'پنجشنبه')]


def private_storage():
    return FileSystemStorage(location=settings.PRIVATE_ROOT)


class ActiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField('حذف‌شده', default=False)
    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def delete(self, *a, **k):
        self.is_deleted = True
        self.save(update_fields=['is_deleted'])


class AcademicYear(models.Model):
    title = models.CharField('سال تحصیلی', max_length=20, unique=True)
    is_current = models.BooleanField('سال جاری', default=False)

    class Meta:
        verbose_name, verbose_name_plural = 'سال تحصیلی', 'سال‌های تحصیلی'

    def __str__(self):
        return self.title


class Term(models.Model):
    year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='terms')
    name = models.CharField('نام نیم‌سال', max_length=30)
    order = models.PositiveSmallIntegerField('ترتیب', default=1)
    is_current = models.BooleanField('نیم‌سال جاری', default=False)

    class Meta:
        ordering = ['year', 'order']
        verbose_name, verbose_name_plural = 'نیم‌سال', 'نیم‌سال‌ها'

    def __str__(self):
        return f'{self.name} {self.year}'


class Classroom(models.Model):
    year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='classrooms')
    grade = models.PositiveSmallIntegerField('پایه', choices=GRADES)
    section = models.CharField('کلاس', max_length=10)
    field_of_study = models.CharField('رشته', max_length=12, choices=FIELDS, default='math')

    class Meta:
        unique_together = ('year', 'grade', 'section')
        ordering = ['grade', 'section']
        verbose_name, verbose_name_plural = 'کلاس', 'کلاس‌ها'

    def __str__(self):
        return f'{self.get_grade_display()} {self.section}'


class Subject(models.Model):
    name = models.CharField('درس', max_length=80)
    units = models.PositiveSmallIntegerField('ضریب (واحد)', default=2)

    class Meta:
        verbose_name, verbose_name_plural = 'درس', 'درس‌ها'

    def __str__(self):
        return self.name


class Enrollment(models.Model):
    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='enrollments')
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name='enrollments')
    year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE)
    is_active = models.BooleanField('فعال', default=True)

    class Meta:
        unique_together = ('student', 'classroom')
        verbose_name, verbose_name_plural = 'ثبت‌نام در کلاس', 'ثبت‌نام‌های کلاس'


class TeacherAssignment(models.Model):
    teacher = models.ForeignKey('accounts.TeacherProfile', on_delete=models.CASCADE, related_name='assignments')
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name='assignments')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='assignments')

    class Meta:
        unique_together = ('classroom', 'subject')
        verbose_name, verbose_name_plural = 'تخصیص معلم', 'تخصیص معلم‌ها'

    def __str__(self):
        return f'{self.subject} – {self.classroom}'


class WeeklySchedule(models.Model):
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE, related_name='schedule')
    weekday = models.PositiveSmallIntegerField('روز', choices=WEEKDAYS)
    period = models.PositiveSmallIntegerField('زنگ', validators=[MinValueValidator(1), MaxValueValidator(8)])
    room = models.CharField('اتاق', max_length=30, blank=True)

    class Meta:
        verbose_name, verbose_name_plural = 'برنامهٔ هفتگی', 'برنامه‌های هفتگی'

    def clean(self):
        if not self.assignment_id:
            return
        same = WeeklySchedule.objects.exclude(pk=self.pk).filter(weekday=self.weekday, period=self.period)
        if same.filter(assignment__teacher=self.assignment.teacher).exists():
            raise ValidationError('این معلم در همین زنگ کلاس دیگری دارد.')
        if same.filter(assignment__classroom=self.assignment.classroom).exists():
            raise ValidationError('این کلاس در همین زنگ درس دیگری دارد.')
        if self.room and same.filter(room=self.room).exists():
            raise ValidationError('این اتاق در همین زنگ اشغال است.')

    def __str__(self):
        return f'{self.get_weekday_display()} زنگ {self.period}'


class AssessmentType(models.Model):
    name = models.CharField('نوع ارزشیابی', max_length=50)
    weight = models.DecimalField('وزن', max_digits=4, decimal_places=2, default=1)

    class Meta:
        verbose_name, verbose_name_plural = 'نوع ارزشیابی', 'انواع ارزشیابی'

    def __str__(self):
        return f'{self.name} (وزن {self.weight})'


class Exam(models.Model):
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE, related_name='exams')
    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name='exams')
    atype = models.ForeignKey(AssessmentType, on_delete=models.PROTECT, verbose_name='نوع')
    title = models.CharField('عنوان', max_length=100)
    date = models.DateField('تاریخ')
    published = models.BooleanField('نمرات منتشر شده', default=False)
    locked = models.BooleanField('قفل (فقط مدیر)', default=False)
    lock_deadline = models.DateTimeField('مهلت ثبت نمره', null=True, blank=True)

    class Meta:
        ordering = ['-date']
        verbose_name, verbose_name_plural = 'آزمون', 'آزمون‌ها'

    @property
    def is_locked(self):
        return self.locked or bool(self.lock_deadline and timezone.now() > self.lock_deadline)

    def __str__(self):
        return f'{self.title} – {self.assignment}'


class Score(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='scores')
    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='scores')
    value = models.DecimalField('نمره', max_digits=4, decimal_places=2, null=True, blank=True,
                                validators=[MinValueValidator(0), MaxValueValidator(20)])
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('exam', 'student')
        verbose_name, verbose_name_plural = 'نمره', 'نمرات'

    def __str__(self):
        return f'{self.student} – {self.exam.title}'


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'present', 'حاضر'
        ABSENT = 'absent', 'غایب'
        LATE = 'late', 'تأخیر'
        EXCUSED = 'excused', 'غیبت موجه'

    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='attendance')
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE, related_name='attendance')
    date = models.DateField('تاریخ')
    period = models.PositiveSmallIntegerField('زنگ', default=1)
    status = models.CharField('وضعیت', max_length=8, choices=Status.choices)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        unique_together = ('student', 'assignment', 'date', 'period')
        ordering = ['-date', 'period']
        verbose_name, verbose_name_plural = 'حضور و غیاب', 'حضور و غیاب'

    def __str__(self):
        return f'{self.student} {self.date} {self.get_status_display()}'


class LeaveRequest(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING = 'pending', 'در انتظار بررسی'
        APPROVED = 'approved', 'تأیید شده'
        REJECTED = 'rejected', 'رد شده'

    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='leaves')
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    date_from = models.DateField('از تاریخ')
    date_to = models.DateField('تا تاریخ')
    reason = models.TextField('دلیل')
    attachment = models.FileField('پیوست', storage=private_storage, upload_to='leave/', blank=True)
    status = models.CharField('وضعیت', max_length=10, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    review_comment = models.CharField('توضیح بررسی‌کننده', max_length=300, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'درخواست مرخصی', 'درخواست‌های مرخصی'


class Homework(SoftDeleteModel):
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE, related_name='homework')
    title = models.CharField('عنوان', max_length=150)
    description = models.TextField('توضیحات', blank=True)
    due_date = models.DateField('مهلت تحویل')
    attachment = models.FileField('پیوست', upload_to='homework/', blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_date']
        verbose_name, verbose_name_plural = 'تکلیف', 'تکالیف'

    def __str__(self):
        return self.title


class Resource(models.Model):
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField('عنوان', max_length=150)
    file = models.FileField('فایل (PDF/تصویر)', upload_to='resources/', blank=True)
    link = models.URLField('پیوند', blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'منبع آموزشی', 'منابع آموزشی'

    def __str__(self):
        return self.title


class Announcement(SoftDeleteModel):
    title = models.CharField('عنوان', max_length=150)
    body = models.TextField('متن')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    classroom = models.ForeignKey(Classroom, null=True, blank=True, on_delete=models.CASCADE,
                                  verbose_name='کلاس (خالی = کل مدرسه)')
    pinned = models.BooleanField('سنجاق‌شده', default=False)
    urgent = models.BooleanField('فوری', default=False)
    is_public = models.BooleanField('نمایش در سایت عمومی', default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pinned', '-created']
        verbose_name, verbose_name_plural = 'اطلاعیه', 'اطلاعیه‌ها'

    def __str__(self):
        return self.title


class ReportComment(models.Model):
    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='report_comments')
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    assignment = models.ForeignKey(TeacherAssignment, on_delete=models.CASCADE)
    text = models.CharField('توضیح معلم', max_length=300, blank=True)

    class Meta:
        unique_together = ('student', 'term', 'assignment')


class DisciplineRecord(SoftDeleteModel):
    class Kind(models.TextChoices):
        COUNSELING = 'counseling', 'یادداشت مشاوره'
        DISCIPLINE = 'discipline', 'انضباطی'

    student = models.ForeignKey('accounts.StudentProfile', on_delete=models.CASCADE, related_name='records')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    kind = models.CharField('نوع', max_length=12, choices=Kind.choices)
    text = models.TextField('متن')
    is_shared = models.BooleanField('قابل مشاهده برای دانش‌آموز و والد', default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'سابقهٔ مشاوره/انضباطی', 'سوابق مشاوره/انضباطی'

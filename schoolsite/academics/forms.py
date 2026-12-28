from datetime import datetime, time
import jdatetime
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from accounts.utils import to_ascii
from .models import Announcement, Classroom, DisciplineRecord, Exam, Homework, LeaveRequest, Resource

INPUT = ('w-full rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 '
         'px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500')


class StyledMixin:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if not isinstance(f.widget, (forms.CheckboxInput, forms.FileInput)):
                f.widget.attrs.setdefault('class', INPUT)


class JalaliDateField(forms.DateField):
    """ورودی تاریخ شمسی (۱۴۰۵/۰۷/۱۵) که به تاریخ میلادی تبدیل می‌شود."""
    widget = forms.TextInput(attrs={'dir': 'ltr', 'placeholder': '1405/07/15', 'autocomplete': 'off'})

    def to_python(self, value):
        if value in self.empty_values:
            return None
        v = to_ascii(value).strip().replace('-', '/')
        try:
            y, m, d = (int(p) for p in v.split('/'))
            return jdatetime.date(y, m, d).togregorian()
        except Exception:  # noqa
            raise ValidationError('تاریخ شمسی نامعتبر است (نمونه: 1405/07/15).')

    def prepare_value(self, value):
        if hasattr(value, 'year') and not isinstance(value, str):
            return jdatetime.date.fromgregorian(date=value).strftime('%Y/%m/%d')
        return value


class ExamForm(StyledMixin, forms.ModelForm):
    date = JalaliDateField(label='تاریخ آزمون')
    lock_date = JalaliDateField(label='آخرین مهلت ثبت نمره (اختیاری)', required=False)

    class Meta:
        model = Exam
        fields = ['title', 'term', 'atype', 'date']

    def save(self, commit=True):
        obj = super().save(commit=False)
        ld = self.cleaned_data.get('lock_date')
        obj.lock_deadline = timezone.make_aware(datetime.combine(ld, time(23, 59))) if ld else None
        if commit:
            obj.save()
        return obj


class HomeworkForm(StyledMixin, forms.ModelForm):
    due_date = JalaliDateField(label='مهلت تحویل')

    class Meta:
        model = Homework
        fields = ['title', 'description', 'due_date', 'attachment']


class ResourceForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Resource
        fields = ['title', 'file', 'link']

    def clean(self):
        d = super().clean()
        if not d.get('file') and not d.get('link'):
            raise ValidationError('فایل یا پیوند را وارد کنید.')
        return d


class LeaveForm(StyledMixin, forms.ModelForm):
    date_from = JalaliDateField(label='از تاریخ')
    date_to = JalaliDateField(label='تا تاریخ')

    class Meta:
        model = LeaveRequest
        fields = ['date_from', 'date_to', 'reason', 'attachment']

    def clean(self):
        d = super().clean()
        if d.get('date_from') and d.get('date_to') and d['date_to'] < d['date_from']:
            raise ValidationError('تاریخ پایان نمی‌تواند قبل از شروع باشد.')
        return d


class AnnouncementForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ['title', 'body', 'classroom', 'pinned', 'urgent', 'is_public']

    def __init__(self, *a, user=None, **k):
        super().__init__(*a, **k)
        if user.role == 'teacher':
            self.fields['classroom'].queryset = Classroom.objects.filter(assignments__teacher__user=user).distinct()
            self.fields['classroom'].required = True
            del self.fields['is_public']


class NoteForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = DisciplineRecord
        fields = ['kind', 'text', 'is_shared']

"""ایمپورت گروهی کاربران از Excel/CSV و تولید گذرواژهٔ اولیه."""
import csv, io, secrets
from django.db import transaction
from .models import User, StudentProfile, ParentProfile, TeacherProfile, CounselorProfile
from .utils import to_ascii

ALPHABET = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
ROLES = {'student': 'student', 'teacher': 'teacher', 'counselor': 'counselor', 'parent': 'parent',
         'دانش‌آموز': 'student', 'معلم': 'teacher', 'مشاور': 'counselor', 'والد': 'parent'}


def gen_password(n=10):
    return ''.join(secrets.choice(ALPHABET) for _ in range(n))


def read_rows(upload):
    name = upload.name.lower()
    if name.endswith('.xlsx'):
        from openpyxl import load_workbook
        ws = load_workbook(upload, read_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        header = [str(h or '').strip().lower() for h in rows[0]]
        return [dict(zip(header, [('' if c is None else str(c)).strip() for c in r])) for r in rows[1:] if any(r)]
    text = upload.read().decode('utf-8-sig')
    return [{k.strip().lower(): (v or '').strip() for k, v in r.items()} for r in csv.DictReader(io.StringIO(text))]


def _new_user(username, role, first, last, phone=''):
    pwd = gen_password()
    u = User(username=username, role=role, first_name=first, last_name=last, phone=phone, must_change_password=True)
    u.set_password(pwd)
    u.save()
    return u, pwd


def import_rows(rows):
    from academics.models import AcademicYear, Classroom, Enrollment
    creds, errors = [], []
    year, _ = AcademicYear.objects.get_or_create(title='۱۴۰۵-۱۴۰۶', defaults={'is_current': True})
    for i, r in enumerate(rows, start=2):
        try:
            with transaction.atomic():
                role = ROLES.get(r.get('role', '').strip().lower())
                code = to_ascii(r.get('code', '')).strip()
                if not role or not code:
                    raise ValueError('نقش یا کد نامعتبر است')
                if User.objects.filter(username=code).exists():
                    raise ValueError(f'کاربر {code} از قبل وجود دارد')
                phone = to_ascii(r.get('phone', ''))
                u, pwd = _new_user(code, role, r.get('first_name', ''), r.get('last_name', ''), phone)
                creds.append((u.get_full_name(), u.get_role_display(), code, pwd))
                if role == 'student':
                    sp = StudentProfile.objects.create(user=u, student_code=code, national_id=to_ascii(r.get('national_id', '')))
                    grade, section = to_ascii(r.get('grade', '')), r.get('section', '')
                    if grade.isdigit() and section:
                        cl, _ = Classroom.objects.get_or_create(year=year, grade=int(grade), section=section,
                                                                defaults={'field_of_study': r.get('field', '') or 'math'})
                        Enrollment.objects.create(student=sp, classroom=cl, year=year)
                    pp = to_ascii(r.get('parent_phone', ''))
                    if pp:
                        parent = User.objects.filter(username=pp).first()
                        if parent is None:
                            parent, ppwd = _new_user(pp, 'parent', 'والد', u.last_name, pp)
                            ParentProfile.objects.create(user=parent)
                            creds.append((parent.get_full_name(), 'والد', pp, ppwd))
                        parent.parent_profile.children.add(sp)
                elif role == 'teacher':
                    TeacherProfile.objects.create(user=u)
                elif role == 'counselor':
                    CounselorProfile.objects.create(user=u)
                elif role == 'parent':
                    pp = ParentProfile.objects.create(user=u)
                    for c in r.get('children', '').replace('؛', ';').split(';'):
                        sp = StudentProfile.objects.filter(student_code=to_ascii(c).strip()).first()
                        if sp:
                            pp.children.add(sp)
        except Exception as e:  # noqa
            errors.append(f'ردیف {i}: {e}')
    return creds, errors

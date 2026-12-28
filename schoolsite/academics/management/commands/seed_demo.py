import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import CounselorProfile, ParentProfile, StudentProfile, TeacherProfile, User
from academics import models as m
from public_site import models as p

PWD = 'Demo@12345'


def mk(username, role, first, last, phone='', **extra):
    u = User(username=username, role=role, first_name=first, last_name=last, phone=phone, must_change_password=False, **extra)
    u.set_password(PWD)
    u.save()
    return u


class Command(BaseCommand):
    help = 'ساخت مدرسهٔ نمونه با داده و حساب‌های دمو برای همهٔ نقش‌ها'

    @transaction.atomic
    def handle(self, *a, **kw):
        if User.objects.filter(username='principal').exists():
            self.stdout.write('داده‌های دمو از قبل وجود دارد.')
            return
        random.seed(42)
        today = timezone.localdate()
        year = m.AcademicYear.objects.create(title='۱۴۰۵-۱۴۰۶', is_current=True)
        t1 = m.Term.objects.create(year=year, name='نیم‌سال اول', order=1, is_current=True)
        m.Term.objects.create(year=year, name='نیم‌سال دوم', order=2)
        quiz = m.AssessmentType.objects.create(name='کوییز ماهانه', weight=1)
        mid = m.AssessmentType.objects.create(name='میان‌ترم', weight=3)
        fin = m.AssessmentType.objects.create(name='پایان‌ترم', weight=4)
        subs = {n: m.Subject.objects.create(name=n, units=u) for n, u in
                [('ریاضی', 4), ('ادبیات فارسی', 3), ('زیست‌شناسی', 3), ('زبان انگلیسی', 2)]}
        classes = [m.Classroom.objects.create(year=year, grade=10, section='الف', field_of_study='math'),
                   m.Classroom.objects.create(year=year, grade=11, section='ب', field_of_study='science')]

        principal = mk('principal', 'principal', 'مریم', 'احمدی', is_staff=True, is_superuser=True)
        t_math = TeacherProfile.objects.create(user=mk('t_math', 'teacher', 'سارا', 'کریمی'))
        t_lit = TeacherProfile.objects.create(user=mk('t_lit', 'teacher', 'نرگس', 'رضایی'))
        owners = {'ریاضی': t_math, 'زبان انگلیسی': t_math, 'ادبیات فارسی': t_lit, 'زیست‌شناسی': t_lit}
        counselor = CounselorProfile.objects.create(user=mk('counselor', 'counselor', 'الهام', 'موسوی'))

        names = [('زهرا', 'حسینی'), ('فاطمه', 'محمدی'), ('مینا', 'صادقی'), ('آرزو', 'قاسمی'), ('یلدا', 'نوری'), ('هانیه', 'کاظمی')]
        students = []
        for i, (f, l) in enumerate(names):
            code = f'400100{i + 1}'
            sp = StudentProfile.objects.create(user=mk(code, 'student', f, l), student_code=code, national_id=f'00{code}')
            m.Enrollment.objects.create(student=sp, classroom=classes[i % 2], year=year)
            students.append(sp)
        for phone, kids in [('09120000001', [0]), ('09120000002', [1, 3])]:
            pp = ParentProfile.objects.create(user=mk(phone, 'parent', 'والد', names[kids[0]][1], phone))
            pp.children.set([students[k] for k in kids])
        counselor.students.set(students[:2])

        assigns = []
        for ci, c in enumerate(classes):
            for si, (n, s) in enumerate(subs.items()):
                a = m.TeacherAssignment.objects.create(teacher=owners[n], classroom=c, subject=s)
                m.WeeklySchedule.objects.create(assignment=a, weekday=si, period=1 + ci, room=f'کلاس {101 + ci}')
                assigns.append(a)
                for atype, title, offset, pub in [(quiz, 'کوییز اول', -30, True), (mid, 'میان‌ترم', -10, True), (fin, 'پایان‌ترم', 20, False)]:
                    ex = m.Exam.objects.create(assignment=a, term=t1, atype=atype, title=title, date=today + timedelta(days=offset), published=pub)
                    if offset < 0:
                        for st in students:
                            if st.classroom == c:
                                m.Score.objects.create(exam=ex, student=st, value=Decimal(random.randint(80, 200)) / 10, updated_by=a.teacher.user)
                m.Homework.objects.create(assignment=a, title=f'تمرین {n}', description='تمرین‌های پایان فصل', due_date=today + timedelta(days=7))
                if ci == 0:
                    m.ReportComment.objects.create(student=students[0], term=t1, assignment=a, text='تلاش شما قابل تقدیر است.')
        statuses = ['present'] * 8 + ['absent', 'late']
        for st in students:
            for a in [x for x in assigns if x.classroom == st.classroom][:1]:
                for d in range(1, 9):
                    m.Attendance.objects.create(student=st, assignment=a, date=today - timedelta(days=d), period=1, status=random.choice(statuses), recorded_by=a.teacher.user)
        m.LeaveRequest.objects.create(student=students[0], submitted_by=User.objects.get(username='09120000001'),
                                      date_from=today, date_to=today + timedelta(days=1), reason='مراجعه به پزشک')
        m.Announcement.objects.create(title='شروع ثبت‌نام کلاس‌های تقویتی', body='ثبت‌نام تا پایان ماه ادامه دارد.', author=principal, pinned=True, urgent=True, is_public=True)
        m.Announcement.objects.create(title='جلسهٔ اولیا', body='جلسهٔ اولیا پنجشنبه برگزار می‌شود.', author=principal, is_public=True)
        m.DisciplineRecord.objects.create(student=students[0], author=counselor.user, kind='counseling', text='جلسهٔ مشاورهٔ تحصیلی؛ برنامه‌ریزی مطالعه.')

        p.SliderImage.objects.create(title='به مدرسهٔ ما خوش آمدید', subtitle='آموزش با کیفیت، رشد همه‌جانبه', order=1)
        p.SliderImage.objects.create(title='ثبت‌نام سال تحصیلی جدید', subtitle='همین حالا اقدام کنید', order=2)
        for i, (t, c) in enumerate([('برگزاری جشنوارهٔ علمی', 'science'), ('قهرمانی تیم والیبال', 'sport'), ('نمایشگاه هنری', 'culture'), ('آغاز سال تحصیلی', 'school')]):
            p.News.objects.create(title=t, summary='گزارش کوتاه از رویداد.', body='متن کامل خبر در اینجا قرار می‌گیرد.\n' * 3, category=c)
        for i, t in enumerate(['شروع امتحانات میان‌ترم', 'روز معلم', 'اردوی علمی']):
            p.Event.objects.create(title=t, date=today + timedelta(days=5 * (i + 1)))
        for n, t, c, y, f in [('نیلوفر رحیمی', 'رتبهٔ ۲۱۰ کنکور تجربی', 'konkur', 1404, True), ('سحر امینی', 'پذیرش در دانشگاه تهران', 'admission', 1404, True),
                              ('ملیکا یوسفی', 'مدال نقرهٔ مسابقات شنا', 'sport', 1404, False), ('دانیا فرهادی', 'برگزیدهٔ المپیاد زیست', 'science', 1403, True)]:
            p.Honor.objects.create(name=n, title=t, category=c, year=y, is_featured=f)
        p.StaffMember.objects.create(name='مریم احمدی', role_title='مدیر مدرسه', bio='۲۰ سال سابقهٔ مدیریت آموزشی', is_management=True, order=1)
        p.StaffMember.objects.create(name='الهام موسوی', role_title='مشاور', is_management=True, order=2)
        p.StaffMember.objects.create(name='سارا کریمی', role_title='دبیر ریاضی', order=3)
        p.StaffMember.objects.create(name='نرگس رضایی', role_title='دبیر ادبیات', order=4)
        for slug, title, body in [('intro', 'معرفی مدرسه', 'مدرسهٔ ما با هدف پرورش دانش‌آموزان توانمند و مسئولیت‌پذیر فعالیت می‌کند.'),
                                  ('history', 'تاریخچه', 'مدرسه در سال ۱۳۶۵ تأسیس شد.'), ('values', 'ارزش‌ها', 'احترام، صداقت، تلاش و خلاقیت.'),
                                  ('rules', 'قوانین مدرسه', 'حضور به‌موقع، رعایت پوشش و احترام متقابل.'),
                                  ('facilities', 'امکانات', 'آزمایشگاه علوم، کتابخانه، نمازخانه، سالن ورزشی.')]:
            p.PageSection.objects.create(slug=slug, title=title, body=body)
        for i, (q, an) in enumerate([('ثبت‌نام چگونه انجام می‌شود؟', 'از طریق مراجعهٔ حضوری و ارائهٔ مدارک.'), ('ساعت کاری دفتر؟', 'شنبه تا چهارشنبه ۸ تا ۱۴.')]):
            p.FAQ.objects.create(question=q, answer=an, order=i)

        self.stdout.write(self.style.SUCCESS('داده‌های دمو ساخته شد. گذرواژهٔ همهٔ حساب‌ها: ' + PWD))
        for r, u in [('مدیر', 'principal'), ('معلم ریاضی/انگلیسی', 't_math'), ('معلم ادبیات/زیست', 't_lit'), ('مشاور', 'counselor'),
                     ('دانش‌آموز', '4001001 (یا 4001002 ...)'), ('والد ۱ فرزند', '09120000001'), ('والد ۲ فرزند', '09120000002')]:
            self.stdout.write(f'  {r}: {u}')

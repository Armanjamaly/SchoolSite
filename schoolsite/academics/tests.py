from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CounselorProfile, ParentProfile, StudentProfile, TeacherProfile, User
from audit.models import AuditLog
from . import models as m
from . import services


def user(username, role, **kw):
    u = User(username=username, role=role, first_name=username, last_name='تست', must_change_password=False, **kw)
    u.set_password('pass12345!')
    u.save()
    return u


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        today = timezone.localdate()
        cls.year = m.AcademicYear.objects.create(title='y', is_current=True)
        cls.term = m.Term.objects.create(year=cls.year, name='t1', is_current=True)
        cls.c1 = m.Classroom.objects.create(year=cls.year, grade=10, section='A')
        cls.c2 = m.Classroom.objects.create(year=cls.year, grade=10, section='B')
        cls.subj = m.Subject.objects.create(name='math', units=4)
        cls.quiz = m.AssessmentType.objects.create(name='quiz', weight=1)
        cls.mid = m.AssessmentType.objects.create(name='mid', weight=3)
        cls.t1 = TeacherProfile.objects.create(user=user('t1', 'teacher'))
        cls.t2 = TeacherProfile.objects.create(user=user('t2', 'teacher'))
        cls.a1 = m.TeacherAssignment.objects.create(teacher=cls.t1, classroom=cls.c1, subject=cls.subj)
        cls.a2 = m.TeacherAssignment.objects.create(teacher=cls.t2, classroom=cls.c2, subject=cls.subj)
        cls.sA = StudentProfile.objects.create(user=user('sA', 'student'), student_code='1')
        cls.sB = StudentProfile.objects.create(user=user('sB', 'student'), student_code='2')
        m.Enrollment.objects.create(student=cls.sA, classroom=cls.c1, year=cls.year)
        m.Enrollment.objects.create(student=cls.sB, classroom=cls.c2, year=cls.year)
        cls.parentA = ParentProfile.objects.create(user=user('pA', 'parent'))
        cls.parentA.children.add(cls.sA)
        cls.cons = CounselorProfile.objects.create(user=user('cons', 'counselor'))
        cls.cons.students.add(cls.sA)
        cls.principal = user('boss', 'principal')
        cls.today = today
        cls.q = m.Exam.objects.create(assignment=cls.a1, term=cls.term, atype=cls.quiz, title='q', date=today, published=True)
        cls.mi = m.Exam.objects.create(assignment=cls.a1, term=cls.term, atype=cls.mid, title='m', date=today, published=True)
        cls.hidden = m.Exam.objects.create(assignment=cls.a1, term=cls.term, atype=cls.mid, title='h', date=today, published=False)
        m.Score.objects.create(exam=cls.q, student=cls.sA, value=Decimal('20'))
        m.Score.objects.create(exam=cls.mi, student=cls.sA, value=Decimal('10'))
        m.Score.objects.create(exam=cls.hidden, student=cls.sA, value=Decimal('0'))
        m.Score.objects.create(exam=m.Exam.objects.create(assignment=cls.a2, term=cls.term, atype=cls.quiz, title='qB', date=today, published=True),
                               student=cls.sB, value=Decimal('15'))

    def login(self, name):
        self.assertTrue(self.client.login(username=name, password='pass12345!'))


class GradeCalcTests(Base):
    def test_weighted_average(self):
        # (20*1 + 10*3) / 4 = 12.5 — آزمون منتشرنشده نباید لحاظ شود
        self.assertEqual(services.subject_average(self.sA, self.term, self.a1), Decimal('12.50'))

    def test_unpublished_included_when_requested(self):
        # میانگین نوع میان‌ترم = (10+0)/2 = 5 → (20*1 + 5*3)/4 = 8.75
        self.assertEqual(services.subject_average(self.sA, self.term, self.a1, published_only=False), Decimal('8.75'))

    def test_term_average_and_pass(self):
        r = services.term_report(self.sA, self.term)
        self.assertEqual(r['average'], Decimal('12.50'))
        self.assertTrue(r['passed'])


class IsolationTests(Base):
    def test_student_cannot_see_other_student_via_param(self):
        self.login('sA')
        r = self.client.get(reverse('portal:me_grades') + f'?student={self.sB.pk}')
        self.assertContains(r, 'sA')
        self.assertNotContains(r, 'sB')

    def test_student_sees_only_published_scores(self):
        self.login('sA')
        r = self.client.get(reverse('portal:me_grades'))
        titles = {s.exam.title for s in r.context['scores']}
        self.assertEqual(titles, {'q', 'm'})

    def test_parent_cannot_switch_to_unrelated_child(self):
        self.login('pA')
        r = self.client.get(reverse('portal:me_grades') + f'?child={self.sB.pk}')
        self.assertEqual(r.context['student'], self.sA)

    def test_student_forbidden_from_teacher_pages(self):
        self.login('sA')
        self.assertEqual(self.client.get(reverse('portal:teacher')).status_code, 403)
        self.assertEqual(self.client.get(reverse('portal:exam_scores', args=[self.q.pk])).status_code, 403)

    def test_teacher_cannot_open_other_teachers_exam(self):
        self.login('t2')
        self.assertEqual(self.client.get(reverse('portal:exam_scores', args=[self.q.pk])).status_code, 404)

    def test_counselor_limited_to_assigned_students(self):
        self.login('cons')
        self.assertEqual(self.client.get(reverse('portal:counselor_student', args=[self.sA.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('portal:counselor_student', args=[self.sB.pk])).status_code, 404)

    def test_parent_cannot_read_counseling_notes_page(self):
        self.login('pA')
        self.assertEqual(self.client.get(reverse('portal:counselor_student', args=[self.sA.pk])).status_code, 403)

    def test_api_scores_isolated(self):
        self.login('sA')
        data = self.client.get('/api/scores/').json()['results']
        self.assertEqual({d['exam_title'] for d in data}, {'q', 'm'})

    def test_leave_file_isolated(self):
        lr = m.LeaveRequest.objects.create(student=self.sA, submitted_by=self.parentA.user, date_from=self.today, date_to=self.today, reason='x')
        self.login('sB')
        self.assertEqual(self.client.get(reverse('portal:leave_file', args=[lr.pk])).status_code, 404)

    def test_anonymous_redirected(self):
        r = self.client.get(reverse('portal:me'))
        self.assertEqual(r.status_code, 302)


class ScoreEntryTests(Base):
    def test_teacher_saves_and_audit_logged(self):
        self.login('t1')
        self.client.post(reverse('portal:exam_scores', args=[self.q.pk]), {f's_{self.sA.pk}': '17.5', 'action': 'save'})
        self.assertEqual(m.Score.objects.get(exam=self.q, student=self.sA).value, Decimal('17.50'))
        log = AuditLog.objects.filter(model_name='Score').latest('created')
        self.assertEqual(log.user.username, 't1')
        self.assertEqual(log.changes['old']['value'], '20.00')

    def test_invalid_score_rejected(self):
        self.login('t1')
        self.client.post(reverse('portal:exam_scores', args=[self.q.pk]), {f's_{self.sA.pk}': '25'})
        self.assertEqual(m.Score.objects.get(exam=self.q, student=self.sA).value, Decimal('20.00'))

    def test_locked_exam_blocks_teacher_not_principal(self):
        self.q.lock_deadline = timezone.now() - timedelta(days=1)
        self.q.save()
        self.login('t1')
        self.client.post(reverse('portal:exam_scores', args=[self.q.pk]), {f's_{self.sA.pk}': '5'})
        self.assertEqual(m.Score.objects.get(exam=self.q, student=self.sA).value, Decimal('20.00'))
        self.client.logout()
        self.login('boss')
        self.client.post(reverse('portal:exam_scores', args=[self.q.pk]), {f's_{self.sA.pk}': '5'})
        self.assertEqual(m.Score.objects.get(exam=self.q, student=self.sA).value, Decimal('5.00'))

    def test_attendance_mark_all(self):
        self.login('t1')
        self.client.post(reverse('portal:attendance', args=[self.a1.pk]), {'date': '1405/07/15', 'period': '1', 'mark_all': '1'})
        self.assertEqual(m.Attendance.objects.filter(assignment=self.a1, status='present').count(), 1)
        self.assertTrue(AuditLog.objects.filter(model_name='Attendance').exists())


class SoftDeleteAndPublicTests(Base):
    def test_soft_delete(self):
        lr = m.LeaveRequest.objects.create(student=self.sA, submitted_by=self.parentA.user, date_from=self.today, date_to=self.today, reason='x')
        lr.delete()
        self.assertEqual(m.LeaveRequest.objects.count(), 0)
        self.assertEqual(m.LeaveRequest.all_objects.count(), 1)

    def test_public_pages_ok(self):
        for name in ['home', 'about', 'honors', 'news', 'faq', 'downloads', 'contact']:
            self.assertEqual(self.client.get(reverse(f'public:{name}')).status_code, 200, name)
        self.assertEqual(self.client.get('/robots.txt').status_code, 200)
        self.assertEqual(self.client.get('/sitemap.xml').status_code, 200)

    def test_force_password_change(self):
        u = user('newbie', 'student')
        u.must_change_password = True
        u.save()
        self.client.login(username='newbie', password='pass12345!')
        r = self.client.get(reverse('portal:home'))
        self.assertRedirects(r, reverse('accounts:password_change'), fetch_redirect_response=False)

    def test_login_rate_limit(self):
        for _ in range(5):
            self.client.post('/accounts/login/', {'username': 'sA', 'password': 'wrong'})
        r = self.client.post('/accounts/login/', {'username': 'sA', 'password': 'pass12345!'})
        self.assertEqual(r.status_code, 429)

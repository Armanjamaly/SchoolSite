import io
from datetime import timedelta

import jdatetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import StudentProfile
from accounts.permissions import role_required
from accounts.utils import to_ascii
from audit.models import AuditLog
from . import services
from .forms import (AnnouncementForm, HomeworkForm, JalaliDateField, LeaveForm, NoteForm, ResourceForm, ExamForm)
from .models import (Announcement, Attendance, Classroom, DisciplineRecord, Exam, Homework, LeaveRequest,
                     ReportComment, Resource, Score, Term, TeacherAssignment, WeeklySchedule, WEEKDAYS, AcademicYear)
from .scoping import assignments_for, class_students, exams_for, students_for

HOME = {'student': 'portal:me', 'parent': 'portal:me', 'teacher': 'portal:teacher',
        'counselor': 'portal:counselor', 'principal': 'portal:principal'}
ME_ROLES = ('student', 'parent', 'principal', 'counselor')


def paginate(request, qs, per=20):
    return Paginator(qs, per).get_page(request.GET.get('page'))


def is_htmx(request):
    return request.headers.get('HX-Request') == 'true'


def build_grid(qs, label):
    cell = {}
    for s in qs:
        cell.setdefault((s.period, s.weekday), []).append(label(s) + (f' ({s.room})' if s.room else ''))
    return [(p, [cell.get((p, d), []) for d in range(6)]) for p in range(1, 9)]


def current_term(request):
    t = request.GET.get('term', '')
    term = Term.objects.filter(pk=int(t)).first() if t.isdigit() else None
    return term or Term.objects.filter(is_current=True).first() or Term.objects.first()


def visible_announcements(classroom):
    return Announcement.objects.filter(Q(classroom__isnull=True) | Q(classroom=classroom) if classroom else Q(classroom__isnull=True))


@login_required
def home(request):
    return redirect(HOME.get(request.user.role, 'public:home'))


# ---------------------------------------------------------------- student / parent side
def get_target_student(request):
    u = request.user
    if u.role == 'student':
        sp = getattr(u, 'student_profile', None)
        if not sp:
            raise Http404
        return sp
    if u.role == 'parent':
        kids = students_for(u)
        cid = request.GET.get('child') or request.session.get('child_id')
        child = kids.filter(pk=int(cid)).first() if str(cid).isdigit() else None
        child = child or kids.first()
        if not child:
            raise Http404
        request.session['child_id'] = child.pk
        return child
    sid = request.GET.get('student', '')
    if not sid.isdigit():
        raise Http404
    return get_object_or_404(students_for(u), pk=int(sid))


def _published_only(request):
    return request.user.role in ('student', 'parent')


@role_required(*ME_ROLES)
def me_dashboard(request):
    s = get_target_student(request)
    cls, today = s.classroom, timezone.localdate()
    exams = Exam.objects.filter(assignment__classroom=cls, date__gte=today).select_related('assignment__subject')[:5] if cls else []
    homework = Homework.objects.filter(assignment__classroom=cls, due_date__gte=today).select_related('assignment__subject')[:5] if cls else []
    notes = DisciplineRecord.objects.filter(student=s, is_shared=True)[:3]
    return render(request, 'portal/me_dashboard.html', {
        'student': s, 'classroom': cls, 'exams': exams, 'homework': homework, 'notes': notes,
        'announcements': visible_announcements(cls)[:5]})


@role_required(*ME_ROLES)
def me_schedule(request):
    s = get_target_student(request)
    cls = s.classroom
    sched = WeeklySchedule.objects.filter(assignment__classroom=cls).select_related('assignment__subject', 'assignment__teacher__user') if cls else []
    from public_site.models import Event
    return render(request, 'portal/me_schedule.html', {
        'student': s, 'days': WEEKDAYS, 'grid': build_grid(sched, lambda x: str(x.assignment.subject)),
        'exams': Exam.objects.filter(assignment__classroom=cls, date__gte=timezone.localdate()).select_related('assignment__subject') if cls else [],
        'events': Event.objects.filter(date__gte=timezone.localdate())[:10]})


@role_required(*ME_ROLES)
def me_grades(request):
    s, term = get_target_student(request), None
    term = current_term(request)
    pub = _published_only(request)
    scores = Score.objects.filter(student=s, exam__term=term, value__isnull=False).select_related('exam__assignment__subject', 'exam__atype').order_by('exam__assignment__subject__name', 'exam__date')
    if pub:
        scores = scores.filter(exam__published=True)
    return render(request, 'portal/me_grades.html', {
        'student': s, 'term': term, 'terms': Term.objects.all(), 'scores': scores,
        'report': services.term_report(s, term, pub)})


@role_required(*ME_ROLES)
def me_attendance(request):
    s = get_target_student(request)
    qs = Attendance.objects.filter(student=s).select_related('assignment__subject')
    counts = {k: n for k, n in qs.values_list('status').annotate(n=Count('id'))}
    labels = dict(Attendance.Status.choices)
    chart = {'labels': [labels[k] for k in labels], 'data': [counts.get(k, 0) for k in labels]}
    return render(request, 'portal/me_attendance.html', {'student': s, 'page': paginate(request, qs, 15), 'chart': chart, 'counts': counts})


def _report_ctx(request):
    s, term, pub = get_target_student(request), current_term(request), _published_only(request)
    year = term.year if term else AcademicYear.objects.filter(is_current=True).first()
    return {'student': s, 'term': term, 'terms': Term.objects.all(), 'report': services.term_report(s, term, pub),
            'annual': services.annual_report(s, year, pub) if year else None,
            'rank': services.rank_in_class(s, term, pub), 'classroom': s.classroom}


@role_required(*ME_ROLES)
def me_report(request):
    return render(request, 'portal/me_report.html', _report_ctx(request))


@role_required(*ME_ROLES)
def me_report_pdf(request):
    html = render(request, 'portal/report_card_pdf.html', _report_ctx(request)).content.decode()
    try:
        from weasyprint import HTML
        pdf = HTML(string=html, base_url=request.build_absolute_uri('/')).write_pdf()
    except Exception:  # weasyprint نصب نیست → نسخهٔ قابل چاپ مرورگر
        return HttpResponse(html)
    resp = HttpResponse(pdf, content_type='application/pdf')
    resp['Content-Disposition'] = 'attachment; filename="report-card.pdf"'
    return resp


@role_required(*ME_ROLES)
def me_homework(request):
    s = get_target_student(request)
    cls = s.classroom
    qs = Homework.objects.filter(assignment__classroom=cls).select_related('assignment__subject') if cls else Homework.objects.none()
    res = Resource.objects.filter(assignment__classroom=cls).select_related('assignment__subject') if cls else []
    return render(request, 'portal/me_homework.html', {'student': s, 'homework': qs, 'resources': res, 'today': timezone.localdate()})


@role_required(*ME_ROLES)
def me_leave(request):
    s = get_target_student(request)
    form = None
    if request.user.role == 'parent':
        form = LeaveForm(request.POST or None, request.FILES or None)
        if request.method == 'POST' and form.is_valid():
            obj = form.save(commit=False)
            obj.student, obj.submitted_by = s, request.user
            obj.save()
            messages.success(request, 'درخواست ثبت شد.')
            return redirect(f"{request.path}?child={s.pk}")
    return render(request, 'portal/me_leave.html', {'student': s, 'form': form, 'leaves': LeaveRequest.objects.filter(student=s)})


@login_required
def leave_file(request, pk):
    lr = get_object_or_404(LeaveRequest.objects.filter(student__in=students_for(request.user)), pk=pk)
    if not lr.attachment:
        raise Http404
    return FileResponse(lr.attachment.open('rb'), as_attachment=True, filename=lr.attachment.name.split('/')[-1])


# ---------------------------------------------------------------- teacher side
@role_required('teacher')
def teacher_dashboard(request):
    assigns = assignments_for(request.user).select_related('classroom', 'subject')
    sched = WeeklySchedule.objects.filter(assignment__in=assigns).select_related('assignment__classroom', 'assignment__subject')
    leaves = LeaveRequest.objects.filter(student__in=students_for(request.user), status='pending').count()
    return render(request, 'portal/teacher_dashboard.html', {
        'assignments': assigns, 'days': WEEKDAYS, 'pending_leaves': leaves,
        'grid': build_grid(sched, lambda x: f'{x.assignment.subject} — {x.assignment.classroom}')})


@role_required('teacher', 'principal')
def class_detail(request, pk):
    a = get_object_or_404(assignments_for(request.user).select_related('classroom', 'subject'), pk=pk)
    q = request.GET.get('q', '').strip()
    students = class_students(a.classroom)
    if q:
        students = students.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q) | Q(student_code__icontains=q))
    if is_htmx(request):
        return render(request, 'portal/_students_rows.html', {'students': students})
    return render(request, 'portal/class_detail.html', {
        'a': a, 'students': students, 'q': q, 'exams': a.exams.select_related('atype', 'term'),
        'homework': a.homework.all()[:5], 'resources': a.resources.all()[:5]})


@role_required('teacher', 'principal')
def exam_new(request, pk):
    a = get_object_or_404(assignments_for(request.user), pk=pk)
    form = ExamForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        exam = form.save(commit=False)
        exam.assignment = a
        exam.save()
        return redirect('portal:exam_scores', pk=exam.pk)
    return render(request, 'portal/form.html', {'form': form, 'title': f'آزمون جدید — {a}'})


def apply_scores(exam, values, user):
    parsed, errors = {}, []
    for sid, raw in values.items():
        raw = to_ascii(raw).strip()
        if raw == '':
            parsed[sid] = None
            continue
        try:
            v = Decimal(raw)
            if not v.is_finite() or not (0 <= v <= 20):
                raise InvalidOperation
        except InvalidOperation:
            errors.append(f'نمرهٔ نامعتبر «{raw}» (باید بین ۰ تا ۲۰ باشد)')
            continue
        parsed[sid] = v.quantize(Decimal('0.01'))
    if errors:
        return errors
    existing = {s.student_id: s for s in exam.scores.all()}
    with transaction.atomic():
        for sid, v in parsed.items():
            obj = existing.get(sid)
            if obj is None:
                if v is not None:
                    Score(exam=exam, student_id=sid, value=v, updated_by=user).save()
            elif obj.value != v:
                obj.value, obj.updated_by = v, user
                obj.save()
    return []


@role_required('teacher', 'principal')
def exam_scores(request, pk):
    exam = get_object_or_404(exams_for(request.user).select_related('assignment__classroom', 'assignment__subject', 'atype', 'term'), pk=pk)
    students = class_students(exam.assignment.classroom)
    locked = exam.is_locked and request.user.role != 'principal'
    if request.method == 'POST':
        action = request.POST.get('action', 'save')
        if locked:
            messages.error(request, 'ثبت نمره قفل شده است؛ فقط مدیر می‌تواند ویرایش کند.')
        elif action in ('publish', 'unpublish'):
            exam.published = action == 'publish'
            exam.save(update_fields=['published'])
            messages.success(request, 'نمرات منتشر شد.' if exam.published else 'انتشار نمرات لغو شد.')
        else:
            errs = apply_scores(exam, {s.pk: request.POST.get(f's_{s.pk}', '') for s in students}, request.user)
            for e in errs:
                messages.error(request, e)
            if not errs:
                messages.success(request, 'نمرات ذخیره شد.')
        return redirect('portal:exam_scores', pk=exam.pk)
    scores = {s.student_id: s.value for s in exam.scores.all()}
    return render(request, 'portal/exam_scores.html', {'exam': exam, 'locked': locked, 'rows': [(s, scores.get(s.pk)) for s in students]})


@role_required('teacher', 'principal')
def exam_export(request, pk):
    from openpyxl import Workbook
    exam = get_object_or_404(exams_for(request.user), pk=pk)
    scores = {s.student_id: s.value for s in exam.scores.all()}
    wb = Workbook()
    ws = wb.active
    ws.append(['کد دانش‌آموزی', 'نام', 'نمره'])
    for s in class_students(exam.assignment.classroom):
        ws.append([s.student_code, s.user.get_full_name(), float(scores[s.pk]) if scores.get(s.pk) is not None else None])
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    resp['Content-Disposition'] = f'attachment; filename="scores-{exam.pk}.xlsx"'
    return resp


@role_required('teacher', 'principal')
@require_POST
def exam_import(request, pk):
    from openpyxl import load_workbook
    exam = get_object_or_404(exams_for(request.user), pk=pk)
    if exam.is_locked and request.user.role != 'principal':
        messages.error(request, 'ثبت نمره قفل شده است.')
        return redirect('portal:exam_scores', pk=pk)
    f = request.FILES.get('file')
    if not f:
        messages.error(request, 'فایلی انتخاب نشده است.')
        return redirect('portal:exam_scores', pk=pk)
    try:
        rows = list(load_workbook(f, read_only=True).active.iter_rows(min_row=2, values_only=True))
    except Exception:  # noqa
        messages.error(request, 'فایل Excel معتبر نیست.')
        return redirect('portal:exam_scores', pk=pk)
    by_code = {s.student_code: s.pk for s in class_students(exam.assignment.classroom)}
    values = {by_code[to_ascii(r[0]).strip()]: ('' if r[2] is None else str(r[2])) for r in rows if r and r[0] is not None and to_ascii(r[0]).strip() in by_code}
    errs = apply_scores(exam, values, request.user)
    for e in errs:
        messages.error(request, e)
    if not errs:
        messages.success(request, f'{len(values)} ردیف وارد شد.')
    return redirect('portal:exam_scores', pk=pk)


def _date_param(src):
    try:
        return JalaliDateField().clean(src.get('date', '')) or timezone.localdate()
    except Exception:  # noqa
        return timezone.localdate()


@role_required('teacher', 'principal')
def attendance_mark(request, pk):
    a = get_object_or_404(assignments_for(request.user).select_related('classroom', 'subject'), pk=pk)
    src = request.POST if request.method == 'POST' else request.GET
    day = _date_param(src)
    p = to_ascii(src.get('period', '1'))
    period = min(max(int(p), 1), 8) if p.isdigit() else 1
    students = class_students(a.classroom)
    valid = {k for k, _ in Attendance.Status.choices}
    if request.method == 'POST':
        for s in students:
            st = 'present' if 'mark_all' in request.POST else request.POST.get(f'st_{s.pk}')
            if st in valid:
                Attendance.objects.update_or_create(student=s, assignment=a, date=day, period=period,
                                                    defaults={'status': st, 'recorded_by': request.user})
        messages.success(request, 'حضور و غیاب ثبت شد.')
        jd = jdatetime.date.fromgregorian(date=day).strftime('%Y/%m/%d')
        return redirect(f"{request.path}?date={jd}&period={period}")
    cur = {x.student_id: x.status for x in Attendance.objects.filter(assignment=a, date=day, period=period)}
    return render(request, 'portal/attendance_mark.html', {
        'a': a, 'day': day, 'period': period, 'rows': [(s, cur.get(s.pk)) for s in students],
        'statuses': Attendance.Status.choices})


def _assignment_form(request, pk, Form, title):
    a = get_object_or_404(assignments_for(request.user), pk=pk)
    form = Form(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.assignment = a
        obj.save()
        messages.success(request, 'ثبت شد.')
        return redirect('portal:class', pk=a.pk)
    return render(request, 'portal/form.html', {'form': form, 'title': f'{title} — {a}', 'multipart': True})


@role_required('teacher', 'principal')
def homework_new(request, pk):
    return _assignment_form(request, pk, HomeworkForm, 'تکلیف جدید')


@role_required('teacher', 'principal')
def resource_new(request, pk):
    return _assignment_form(request, pk, ResourceForm, 'منبع آموزشی جدید')


@role_required('teacher', 'principal')
def comments_edit(request, pk):
    a = get_object_or_404(assignments_for(request.user).select_related('classroom', 'subject'), pk=pk)
    term = current_term(request)
    students = class_students(a.classroom)
    if request.method == 'POST':
        for s in students:
            ReportComment.objects.update_or_create(student=s, term=term, assignment=a,
                                                   defaults={'text': request.POST.get(f'c_{s.pk}', '')[:300]})
        messages.success(request, 'توضیحات کارنامه ذخیره شد.')
        return redirect(request.get_full_path())
    cur = {c.student_id: c.text for c in ReportComment.objects.filter(assignment=a, term=term)}
    return render(request, 'portal/comments.html', {'a': a, 'term': term, 'rows': [(s, cur.get(s.pk, '')) for s in students]})


@role_required('teacher', 'principal')
def leave_review(request):
    qs = LeaveRequest.objects.filter(student__in=students_for(request.user)).select_related('student__user').order_by('status', '-created')
    if request.method == 'POST':
        rid, decision = request.POST.get('id', ''), request.POST.get('decision')
        if rid.isdigit() and decision in ('approved', 'rejected'):
            lr = get_object_or_404(qs, pk=int(rid))
            lr.status, lr.reviewed_by = decision, request.user
            lr.review_comment = request.POST.get('comment', '')[:300]
            lr.save()
            messages.success(request, 'نتیجهٔ بررسی ثبت شد.')
        return redirect('portal:leave_review')
    return render(request, 'portal/leave_review.html', {'page': paginate(request, qs, 15)})


@role_required('teacher', 'principal')
def announcement_new(request):
    form = AnnouncementForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.author = request.user
        obj.save()
        messages.success(request, 'اطلاعیه منتشر شد.')
        return redirect('portal:home')
    return render(request, 'portal/form.html', {'form': form, 'title': 'اطلاعیهٔ جدید'})


# ---------------------------------------------------------------- counselor
@role_required('counselor', 'principal')
def counselor_home(request):
    q = request.GET.get('q', '').strip()
    students = students_for(request.user)
    if q:
        students = students.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q) | Q(student_code__icontains=q))
    term = current_term(request)
    rows = []
    for s in students.order_by('user__last_name')[:100]:
        att = Attendance.objects.filter(student=s)
        rows.append({'s': s, 'avg': services.term_report(s, term, False)['average'],
                     'absent': att.filter(status='absent').count(), 'late': att.filter(status='late').count()})
    return render(request, 'portal/counselor_home.html', {'rows': rows, 'q': q})


@role_required('counselor', 'principal')
def counselor_student(request, pk):
    s = get_object_or_404(students_for(request.user), pk=pk)
    form = NoteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.student, obj.author = s, request.user
        obj.save()
        messages.success(request, 'یادداشت ثبت شد.')
        return redirect('portal:counselor_student', pk=pk)
    trend = [(t, services.term_report(s, t, False)['average']) for t in Term.objects.all()]
    att = {k: n for k, n in Attendance.objects.filter(student=s).values_list('status').annotate(n=Count('id'))}
    return render(request, 'portal/counselor_student.html', {
        's': s, 'form': form, 'trend': trend, 'att': att,
        'records': DisciplineRecord.objects.filter(student=s).select_related('author')})


# ---------------------------------------------------------------- principal
@role_required('principal')
def principal_home(request):
    term = current_term(request)
    total_att = Attendance.objects.filter(date__gte=timezone.localdate() - timedelta(days=30))
    n = total_att.count()
    rate = round(100 * total_att.exclude(status='absent').count() / n, 1) if n else None
    classes = []
    for c in Classroom.objects.all():
        avg = Score.objects.filter(exam__assignment__classroom=c, exam__term=term, value__isnull=False).aggregate(a=Avg('value'))['a']
        classes.append({'c': c, 'avg': round(avg, 2) if avg is not None else None})
    at_risk = []
    for s in StudentProfile.objects.select_related('user')[:300]:
        avg = services.term_report(s, term, False)['average']
        ab = Attendance.objects.filter(student=s, status='absent').count()
        if (avg is not None and avg < 12) or ab >= 5:
            at_risk.append({'s': s, 'avg': avg, 'absent': ab})
    size = {c.pk: c.enrollments.filter(is_active=True).count() for c in Classroom.objects.all()}
    progress = []
    for a in (TeacherAssignment.objects.select_related('teacher__user', 'subject', 'classroom')
              .annotate(ne=Count('exams', distinct=True), filled=Count('exams__scores', filter=Q(exams__scores__value__isnull=False)))):
        expected = a.ne * size.get(a.classroom_id, 0)
        progress.append({'a': a, 'exams': a.ne, 'pct': round(100 * a.filled / expected) if expected else 0})
    return render(request, 'portal/principal_home.html', {
        'term': term, 'rate': rate, 'classes': classes, 'at_risk': at_risk, 'progress': progress,
        'students_n': StudentProfile.objects.count(), 'assignments': TeacherAssignment.objects.select_related('subject', 'classroom', 'teacher__user'),
        'chart': {'labels': [str(x['c']) for x in classes], 'data': [float(x['avg'] or 0) for x in classes]}})


@role_required('principal')
def audit_log(request):
    qs = AuditLog.objects.select_related('user')
    q = request.GET.get('q', '').strip()
    model = request.GET.get('model', '')
    if q:
        qs = qs.filter(Q(object_repr__icontains=q) | Q(user__username__icontains=q) | Q(user__last_name__icontains=q))
    if model in ('Score', 'Attendance'):
        qs = qs.filter(model_name=model)
    return render(request, 'portal/audit_log.html', {'page': paginate(request, qs, 30), 'q': q, 'model': model})


@role_required('principal')
@require_POST
def exam_lock(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    exam.locked = not exam.locked
    exam.save(update_fields=['locked'])
    messages.success(request, 'آزمون قفل شد.' if exam.locked else 'قفل آزمون باز شد.')
    return redirect('portal:exam_scores', pk=pk)


@role_required('principal')
def export_grades(request):
    from openpyxl import Workbook
    term = current_term(request)
    wb = Workbook()
    ws = wb.active
    ws.append(['کلاس', 'کد دانش‌آموزی', 'نام', 'میانگین نیم‌سال'])
    for c in Classroom.objects.all():
        for s in class_students(c):
            avg = services.term_report(s, term, False)['average']
            ws.append([str(c), s.student_code, s.user.get_full_name(), float(avg) if avg is not None else None])
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    resp['Content-Disposition'] = 'attachment; filename="grades.xlsx"'
    return resp

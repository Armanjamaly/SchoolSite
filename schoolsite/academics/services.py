from decimal import Decimal
from statistics import mean
from .models import ReportComment, Score
from .scoping import class_students

Q2 = Decimal('0.01')
PASS_MARK = Decimal('10')


def subject_average(student, term, assignment, published_only=True):
    """میانگین وزنی: میانگین هر نوع ارزشیابی × وزن آن نوع، تقسیم بر مجموع وزن‌های موجود."""
    qs = Score.objects.filter(student=student, exam__term=term, exam__assignment=assignment,
                              value__isnull=False).select_related('exam__atype')
    if published_only:
        qs = qs.filter(exam__published=True)
    groups = {}
    for s in qs:
        groups.setdefault(s.exam.atype_id, {'w': s.exam.atype.weight, 'v': []})['v'].append(s.value)
    if not groups:
        return None
    num = sum(sum(g['v']) / len(g['v']) * g['w'] for g in groups.values())
    den = sum(g['w'] for g in groups.values())
    return (num / den).quantize(Q2) if den else None


def term_report(student, term, published_only=True):
    cls, rows, total, units = student.classroom, [], Decimal(0), 0
    if cls and term:
        comments = {c.assignment_id: c.text for c in ReportComment.objects.filter(student=student, term=term)}
        for a in cls.assignments.select_related('subject', 'teacher__user').order_by('subject__name'):
            avg = subject_average(student, term, a, published_only)
            rows.append({'subject': a.subject, 'teacher': a.teacher, 'average': avg,
                         'comment': comments.get(a.pk, ''), 'passed': avg is not None and avg >= PASS_MARK})
            if avg is not None:
                total += avg * a.subject.units
                units += a.subject.units
    avg = (total / units).quantize(Q2) if units else None
    return {'rows': rows, 'average': avg, 'passed': avg is not None and avg >= PASS_MARK}


def annual_report(student, year, published_only=True):
    terms = [(t, term_report(student, t, published_only)['average']) for t in year.terms.order_by('order')]
    vals = [a for _, a in terms if a is not None]
    avg = Decimal(mean(vals)).quantize(Q2) if vals else None
    return {'terms': terms, 'average': avg, 'passed': avg is not None and avg >= PASS_MARK}


def rank_in_class(student, term, published_only=True):
    cls = student.classroom
    if not cls or not term:
        return None
    mine = term_report(student, term, published_only)['average']
    if mine is None:
        return None
    mates = class_students(cls)
    avgs = [term_report(m, term, published_only)['average'] for m in mates]
    return {'rank': 1 + sum(1 for a in avgs if a is not None and a > mine), 'of': len(avgs)}

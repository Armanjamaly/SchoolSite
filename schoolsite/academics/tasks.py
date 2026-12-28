from celery import shared_task


@shared_task
def render_report_pdf(student_id, term_id):
    """نمونهٔ کار پس‌زمینه: تولید PDF کارنامه و ذخیره در media/reports."""
    from django.conf import settings
    from django.template.loader import render_to_string
    from accounts.models import StudentProfile
    from . import services
    from .models import Term
    s, t = StudentProfile.objects.get(pk=student_id), Term.objects.get(pk=term_id)
    html = render_to_string('portal/report_card_pdf.html', {
        'student': s, 'term': t, 'report': services.term_report(s, t), 'classroom': s.classroom})
    from weasyprint import HTML
    out = settings.MEDIA_ROOT / 'reports'
    out.mkdir(parents=True, exist_ok=True)
    path = out / f'report-{student_id}-{term_id}.pdf'
    HTML(string=html).write_pdf(str(path))
    return str(path)

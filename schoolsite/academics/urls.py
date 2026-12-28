from django.urls import path
from . import views as v

app_name = 'portal'
urlpatterns = [
    path('', v.home, name='home'),
    path('me/', v.me_dashboard, name='me'),
    path('me/schedule/', v.me_schedule, name='me_schedule'),
    path('me/grades/', v.me_grades, name='me_grades'),
    path('me/attendance/', v.me_attendance, name='me_attendance'),
    path('me/report/', v.me_report, name='me_report'),
    path('me/report.pdf', v.me_report_pdf, name='me_report_pdf'),
    path('me/homework/', v.me_homework, name='me_homework'),
    path('me/leave/', v.me_leave, name='me_leave'),
    path('leave/<int:pk>/file/', v.leave_file, name='leave_file'),
    path('teacher/', v.teacher_dashboard, name='teacher'),
    path('teacher/class/<int:pk>/', v.class_detail, name='class'),
    path('teacher/class/<int:pk>/exam/new/', v.exam_new, name='exam_new'),
    path('teacher/class/<int:pk>/attendance/', v.attendance_mark, name='attendance'),
    path('teacher/class/<int:pk>/homework/new/', v.homework_new, name='homework_new'),
    path('teacher/class/<int:pk>/resource/new/', v.resource_new, name='resource_new'),
    path('teacher/class/<int:pk>/comments/', v.comments_edit, name='comments'),
    path('teacher/exam/<int:pk>/', v.exam_scores, name='exam_scores'),
    path('teacher/exam/<int:pk>/export/', v.exam_export, name='exam_export'),
    path('teacher/exam/<int:pk>/import/', v.exam_import, name='exam_import'),
    path('teacher/leave/', v.leave_review, name='leave_review'),
    path('announce/', v.announcement_new, name='announce'),
    path('counselor/', v.counselor_home, name='counselor'),
    path('counselor/student/<int:pk>/', v.counselor_student, name='counselor_student'),
    path('principal/', v.principal_home, name='principal'),
    path('principal/audit/', v.audit_log, name='audit'),
    path('principal/exam/<int:pk>/lock/', v.exam_lock, name='exam_lock'),
    path('principal/export/', v.export_grades, name='export_grades'),
]

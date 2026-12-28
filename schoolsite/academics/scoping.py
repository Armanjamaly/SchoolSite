"""محدودسازی سطح queryset — تنها منبع تصمیم دربارهٔ «چه کسی چه چیزی را می‌بیند»."""
from accounts.models import StudentProfile
from .models import Exam, TeacherAssignment


def students_for(user):
    qs = StudentProfile.objects.select_related('user')
    r = user.role
    if r == 'principal':
        return qs
    if r == 'teacher':
        return qs.filter(enrollments__is_active=True,
                         enrollments__classroom__assignments__teacher__user=user).distinct()
    if r == 'counselor':
        return qs.filter(counselors__user=user)
    if r == 'parent':
        return qs.filter(parents__user=user)
    if r == 'student':
        return qs.filter(user=user)
    return qs.none()


def assignments_for(user):
    if user.role == 'principal':
        return TeacherAssignment.objects.all()
    if user.role == 'teacher':
        return TeacherAssignment.objects.filter(teacher__user=user)
    return TeacherAssignment.objects.none()


def exams_for(user):
    return Exam.objects.filter(assignment__in=assignments_for(user))


def class_students(classroom):
    return (StudentProfile.objects.filter(enrollments__is_active=True, enrollments__classroom=classroom)
            .select_related('user').distinct().order_by('user__last_name', 'user__first_name'))

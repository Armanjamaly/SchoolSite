from django.contrib import admin
from . import models as m


class SoftAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        return self.model.all_objects.all()


for model in (m.AcademicYear, m.Term, m.Subject, m.AssessmentType, m.Enrollment, m.Resource, m.ReportComment):
    admin.site.register(model)


@admin.register(m.Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'field_of_study', 'year')


@admin.register(m.TeacherAssignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('subject', 'classroom', 'teacher')
    list_filter = ('classroom',)


@admin.register(m.WeeklySchedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'weekday', 'period', 'room')
    list_filter = ('weekday',)


@admin.register(m.Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'assignment', 'term', 'date', 'published', 'locked')
    list_filter = ('term', 'published', 'locked')


@admin.register(m.Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'value', 'updated_by')
    raw_id_fields = ('student', 'exam')


@admin.register(m.Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'date', 'period', 'status')
    list_filter = ('status', 'date')


for model in (m.LeaveRequest, m.Homework, m.Announcement, m.DisciplineRecord):
    admin.site.register(model, SoftAdmin)

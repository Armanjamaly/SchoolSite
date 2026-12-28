from rest_framework import generics, serializers
from .models import Attendance, Score
from .scoping import students_for


class ScoreSerializer(serializers.ModelSerializer):
    student = serializers.CharField(source='student.user.get_full_name')
    subject = serializers.CharField(source='exam.assignment.subject.name')
    exam_title = serializers.CharField(source='exam.title')
    date = serializers.DateField(source='exam.date')

    class Meta:
        model = Score
        fields = ['student', 'subject', 'exam_title', 'date', 'value']


class AttendanceSerializer(serializers.ModelSerializer):
    student = serializers.CharField(source='student.user.get_full_name')
    subject = serializers.CharField(source='assignment.subject.name')

    class Meta:
        model = Attendance
        fields = ['student', 'subject', 'date', 'period', 'status']


class ScoreList(generics.ListAPIView):
    serializer_class = ScoreSerializer

    def get_queryset(self):
        u = self.request.user
        qs = (Score.objects.filter(student__in=students_for(u), value__isnull=False)
              .select_related('student__user', 'exam__assignment__subject').order_by('-exam__date', 'id'))
        if u.role in ('student', 'parent'):
            qs = qs.filter(exam__published=True)
        elif u.role == 'teacher':
            qs = qs.filter(exam__assignment__teacher__user=u)
        elif u.role not in ('principal', 'counselor'):
            qs = qs.none()
        return qs


class AttendanceList(generics.ListAPIView):
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        u = self.request.user
        qs = Attendance.objects.filter(student__in=students_for(u)).select_related('student__user', 'assignment__subject')
        return qs.filter(assignment__teacher__user=u) if u.role == 'teacher' else qs

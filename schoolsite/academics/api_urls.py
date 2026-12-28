from django.urls import path
from . import api

urlpatterns = [
    path('scores/', api.ScoreList.as_view(), name='api_scores'),
    path('attendance/', api.AttendanceList.as_view(), name='api_attendance'),
]

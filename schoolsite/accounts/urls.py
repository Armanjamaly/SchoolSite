from django.contrib.auth.views import LogoutView
from django.urls import path
from . import views

app_name = 'accounts'
urlpatterns = [
    path('login/', views.RateLimitedLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('password-change/', views.ForcedPasswordChangeView.as_view(), name='password_change'),
    path('import/', views.import_users, name='import_users'),
]

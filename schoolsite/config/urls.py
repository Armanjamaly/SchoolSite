from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = 'مدیریت سایت مدرسه'
urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('portal/', include('academics.urls')),
    path('api/', include('academics.api_urls')),
    path('', include('public_site.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

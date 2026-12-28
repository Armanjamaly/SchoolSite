from django.contrib.sitemaps.views import sitemap
from django.urls import path
from . import views as v
from .sitemaps import NewsSitemap, StaticSitemap

app_name = 'public'
urlpatterns = [
    path('', v.home, name='home'),
    path('about/', v.about, name='about'),
    path('honors/', v.honors, name='honors'),
    path('news/', v.news_list, name='news'),
    path('news/<int:pk>/', v.news_detail, name='news_detail'),
    path('faq/', v.faq, name='faq'),
    path('downloads/', v.downloads, name='downloads'),
    path('contact/', v.contact, name='contact'),
    path('robots.txt', v.robots),
    path('sitemap.xml', sitemap, {'sitemaps': {'static': StaticSitemap, 'news': NewsSitemap}}),
    path('manifest.json', v.manifest),
    path('sw.js', v.service_worker),
    path('offline/', v.offline, name='offline'),
]

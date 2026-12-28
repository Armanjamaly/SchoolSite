from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from .models import News


class StaticSitemap(Sitemap):
    priority = 0.6
    def items(self): return ['public:home', 'public:about', 'public:honors', 'public:news', 'public:faq', 'public:downloads', 'public:contact']
    def location(self, item): return reverse(item)


class NewsSitemap(Sitemap):
    def items(self): return News.objects.filter(is_published=True)
    def lastmod(self, obj): return obj.published_at

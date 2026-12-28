from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import cache_page

from academics.models import Announcement
from .forms import ContactForm
from .models import (DownloadFile, Event, FAQ, GalleryImage, Honor, News, PageSection, SliderImage, StaffMember)

CACHE = 60 * 5


def home(request):
    # بخش‌های عمومی با fragment cache داخل تمپلیت کش می‌شوند (فرم تماس CSRF دارد و نباید کل صفحه کش شود)
    ctx = {
        'slides': SliderImage.objects.filter(is_active=True),
        'announcements': Announcement.objects.filter(is_public=True).order_by('-pinned', '-urgent', '-created')[:5],
        'news': News.objects.filter(is_published=True)[:6],
        'events': Event.objects.filter(date__gte=timezone.localdate())[:5],
        'honors': Honor.objects.filter(is_featured=True)[:8],
        'gallery': GalleryImage.objects.all()[:8],
        'staff': StaffMember.objects.filter(is_management=True)[:4],
        'intro': PageSection.objects.filter(slug='intro').first(),
        'form': ContactForm(),
    }
    return render(request, 'public/home.html', ctx)


@cache_page(CACHE)
def about(request):
    sections = {s.slug: s for s in PageSection.objects.all()}
    return render(request, 'public/about.html', {
        'sections': sections, 'management': StaffMember.objects.filter(is_management=True),
        'teachers': StaffMember.objects.filter(is_management=False)})


@cache_page(CACHE)
def honors(request):
    qs = Honor.objects.all()
    cat, year = request.GET.get('category', ''), request.GET.get('year', '')
    if cat in dict(Honor.Category.choices):
        qs = qs.filter(category=cat)
    if year.isdigit():
        qs = qs.filter(year=int(year))
    return render(request, 'public/honors.html', {
        'honors': qs, 'cat': cat, 'year': year, 'categories': Honor.Category.choices,
        'years': Honor.objects.order_by('-year').values_list('year', flat=True).distinct()})


def news_list(request):
    qs = News.objects.filter(is_published=True)
    q, cat = request.GET.get('q', '').strip(), request.GET.get('category', '')
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q))
    if cat in dict(News.Category.choices):
        qs = qs.filter(category=cat)
    page = Paginator(qs, 9).get_page(request.GET.get('page'))
    tpl = 'public/_news_items.html' if request.headers.get('HX-Request') == 'true' else 'public/news_list.html'
    return render(request, tpl, {'page': page, 'q': q, 'cat': cat, 'categories': News.Category.choices})


def news_detail(request, pk):
    return render(request, 'public/news_detail.html', {'item': get_object_or_404(News, pk=pk, is_published=True)})


@cache_page(CACHE)
def faq(request):
    return render(request, 'public/faq.html', {'items': FAQ.objects.all()})


@cache_page(CACHE)
def downloads(request):
    return render(request, 'public/downloads.html', {'files': DownloadFile.objects.all()})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        ip = request.META.get('REMOTE_ADDR', '')
        key = f'contact:{ip}'
        if form.cleaned_data.get('website'):
            return redirect('public:home')
        if cache.get(key, 0) >= 5:
            messages.error(request, 'تعداد پیام‌های ارسالی زیاد است. بعداً تلاش کنید.')
        else:
            form.save()
            cache.set(key, cache.get(key, 0) + 1, 3600)
            messages.success(request, 'پیام شما ثبت شد. به‌زودی پاسخ می‌دهیم.')
            return redirect('public:contact')
    return render(request, 'public/contact.html', {'form': form})


def robots(request):
    body = f"User-agent: *\nDisallow: /portal/\nDisallow: /admin/\nDisallow: /accounts/\nSitemap: {request.build_absolute_uri('/sitemap.xml')}\n"
    return HttpResponse(body, content_type='text/plain')


def manifest(request):
    return JsonResponse({
        'name': 'پورتال مدرسه', 'short_name': 'مدرسه', 'lang': 'fa', 'dir': 'rtl', 'start_url': '/portal/',
        'display': 'standalone', 'background_color': '#ffffff', 'theme_color': '#be3a7c',
        'icons': [{'src': '/static/icons/icon.svg', 'sizes': 'any', 'type': 'image/svg+xml', 'purpose': 'any maskable'}]})


def service_worker(request):
    js = """const CACHE='school-v1';
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['/offline/']))));
self.addEventListener('fetch',e=>{if(e.request.mode==='navigate'){e.respondWith(fetch(e.request).catch(()=>caches.match('/offline/')));}});"""
    return HttpResponse(js, content_type='application/javascript')


def offline(request):
    return render(request, 'pwa/offline.html')

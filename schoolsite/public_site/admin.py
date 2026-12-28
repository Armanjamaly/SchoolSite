from django.contrib import admin
from . import models as m

for model in (m.SliderImage, m.Event, m.GalleryImage, m.StaffMember, m.PageSection, m.FAQ, m.DownloadFile):
    admin.site.register(model)


@admin.register(m.News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'is_published', 'published_at')
    list_filter = ('category', 'is_published')
    search_fields = ('title',)


@admin.register(m.Honor)
class HonorAdmin(admin.ModelAdmin):
    list_display = ('name', 'title', 'category', 'year', 'is_featured')
    list_filter = ('category', 'year')


@admin.register(m.ContactMessage)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'created', 'is_read')
    list_filter = ('is_read',)

from django.db import models
from django.urls import reverse
from django.utils import timezone


class SliderImage(models.Model):
    title = models.CharField('عنوان', max_length=120)
    subtitle = models.CharField('زیرعنوان', max_length=200, blank=True)
    image = models.ImageField('تصویر', upload_to='slider/', blank=True)
    link = models.CharField('پیوند', max_length=200, blank=True)
    order = models.PositiveSmallIntegerField('ترتیب', default=0)
    is_active = models.BooleanField('فعال', default=True)

    class Meta:
        ordering = ['order']
        verbose_name, verbose_name_plural = 'اسلاید', 'اسلایدر'

    def __str__(self):
        return self.title


class News(models.Model):
    class Category(models.TextChoices):
        SCHOOL = 'school', 'اخبار مدرسه'
        SCIENCE = 'science', 'علمی'
        SPORT = 'sport', 'ورزشی'
        CULTURE = 'culture', 'فرهنگی و هنری'

    title = models.CharField('عنوان', max_length=200)
    summary = models.CharField('خلاصه', max_length=300, blank=True)
    body = models.TextField('متن')
    image = models.ImageField('تصویر', upload_to='news/', blank=True)
    category = models.CharField('دسته', max_length=10, choices=Category.choices, default=Category.SCHOOL)
    is_published = models.BooleanField('منتشر شده', default=True)
    published_at = models.DateTimeField('زمان انتشار', default=timezone.now)

    class Meta:
        ordering = ['-published_at']
        verbose_name, verbose_name_plural = 'خبر', 'اخبار'

    def get_absolute_url(self):
        return reverse('public:news_detail', args=[self.pk])

    def __str__(self):
        return self.title


class Event(models.Model):
    title = models.CharField('عنوان', max_length=150)
    date = models.DateField('تاریخ')
    description = models.CharField('توضیح', max_length=300, blank=True)

    class Meta:
        ordering = ['date']
        verbose_name, verbose_name_plural = 'رویداد / تقویم آموزشی', 'رویدادها و تقویم آموزشی'

    def __str__(self):
        return self.title


class GalleryImage(models.Model):
    title = models.CharField('عنوان', max_length=120, blank=True)
    image = models.ImageField('تصویر', upload_to='gallery/')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'تصویر گالری', 'گالری'


class Honor(models.Model):
    class Category(models.TextChoices):
        KONKUR = 'konkur', 'رتبه‌های کنکور'
        ADMISSION = 'admission', 'پذیرش دانشگاه'
        SPORT = 'sport', 'ورزشی'
        SCIENCE = 'science', 'علمی'
        CULTURE = 'culture', 'فرهنگی و هنری'
        TOP = 'top', 'دانش‌آموزان برتر'

    name = models.CharField('نام', max_length=100)
    title = models.CharField('عنوان افتخار', max_length=200)
    category = models.CharField('دسته', max_length=10, choices=Category.choices)
    year = models.PositiveSmallIntegerField('سال (شمسی)')
    image = models.ImageField('تصویر', upload_to='honors/', blank=True)
    is_featured = models.BooleanField('نمایش در صفحهٔ اصلی', default=False)

    class Meta:
        ordering = ['-year', 'name']
        verbose_name, verbose_name_plural = 'افتخار', 'افتخارات'


class StaffMember(models.Model):
    name = models.CharField('نام', max_length=100)
    role_title = models.CharField('سمت', max_length=100)
    bio = models.TextField('معرفی', blank=True)
    photo = models.ImageField('عکس', upload_to='staff/', blank=True)
    is_management = models.BooleanField('عضو مدیریت', default=False)
    order = models.PositiveSmallIntegerField('ترتیب', default=0)

    class Meta:
        ordering = ['order']
        verbose_name, verbose_name_plural = 'عضو کادر', 'کادر مدرسه'


class PageSection(models.Model):
    slug = models.SlugField('شناسه', unique=True, help_text='intro, history, values, rules, facilities')
    title = models.CharField('عنوان', max_length=100)
    body = models.TextField('متن')

    class Meta:
        verbose_name, verbose_name_plural = 'بخش صفحه', 'بخش‌های صفحهٔ درباره'

    def __str__(self):
        return self.title


class FAQ(models.Model):
    question = models.CharField('پرسش', max_length=250)
    answer = models.TextField('پاسخ')
    order = models.PositiveSmallIntegerField('ترتیب', default=0)

    class Meta:
        ordering = ['order']
        verbose_name, verbose_name_plural = 'پرسش متداول', 'پرسش‌های متداول'


class DownloadFile(models.Model):
    title = models.CharField('عنوان', max_length=150)
    file = models.FileField('فایل', upload_to='downloads/')
    description = models.CharField('توضیح', max_length=250, blank=True)

    class Meta:
        verbose_name, verbose_name_plural = 'فایل دانلود', 'دانلودها'


class ContactMessage(models.Model):
    name = models.CharField('نام', max_length=100)
    phone = models.CharField('تلفن', max_length=20, blank=True)
    email = models.EmailField('ایمیل', blank=True)
    subject = models.CharField('موضوع', max_length=150)
    message = models.TextField('پیام')
    created = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField('خوانده شده', default=False)

    class Meta:
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'پیام تماس', 'پیام‌های تماس'

# پورتال مدرسهٔ دخترانه — Django + Tailwind + HTMX

پورتال چندنقشی (دانش‌آموز، والد، معلم، مشاور، مدیر) به‌همراه سایت عمومی؛ تمام رابط فارسی و RTL، تاریخ‌ها شمسی (`jdatetime`)، فونت Vazirmatn.

## راه‌اندازی سریع (توسعه، SQLite)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo          # داده و حساب‌های دمو
python manage.py runserver
```
سایت: http://127.0.0.1:8000 — ادمین: `/admin/` (با حساب `principal`)

## حساب‌های دمو (گذرواژهٔ همه: `Demo@12345`)
| نقش | نام کاربری |
|---|---|
| مدیر (دسترسی ادمین) | `principal` |
| معلم ریاضی/انگلیسی | `t_math` |
| معلم ادبیات/زیست | `t_lit` |
| مشاور | `counselor` |
| دانش‌آموز | `4001001` … `4001006` (کد دانش‌آموزی) |
| والد (یک فرزند) | `09120000001` |
| والد (دو فرزند، با سوییچر) | `09120000002` |

> حساب‌های دمو `must_change_password=False` دارند. کاربران ایمپورت‌شده در اولین ورود مجبور به تغییر گذرواژه‌اند.

## اجرا با Docker (PostgreSQL + Redis + Celery)
```bash
cp .env.example .env     # SECRET_KEY و ALLOWED_HOSTS را تنظیم کنید
docker compose up --build
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo   # اختیاری
```

## ساختار
- `accounts` — کاربر سفارشی با نقش، پروفایل‌ها، ورود چندفیلدی (نام کاربری / کد دانش‌آموزی / کد ملی / موبایل)، محدودیت تلاش ورود (۵ بار / ۱۵ دقیقه)، تغییر اجباری گذرواژه، ایمپورت Excel/CSV و برگهٔ چاپی گذرواژه‌ها.
- `academics` — کلاس، درس، ترم، تخصیص معلم، برنامهٔ هفتگی (با تشخیص تداخل معلم/کلاس/اتاق)، آزمون و نمره (وزن‌دار، قفل مهلت)، حضور و غیاب، مرخصی، تکلیف، منبع، اطلاعیه، سوابق مشاوره، کارنامه (HTML/PDF)، پنل‌های همهٔ نقش‌ها، API فقط‌خواندنی.
- `public_site` — صفحات عمومی، اسلایدر، اخبار با جستجوی HTMX، افتخارات با فیلتر، گالری، FAQ، دانلودها، فرم تماس، sitemap/robots، PWA.
- `audit` — لاگ ممیزی خودکار برای نمرات و حضور و غیاب (چه کسی، چه چیزی، کی؛ مقدار قبل/بعد).

## ایزولهٔ داده
همهٔ دسترسی‌ها از `academics/scoping.py` (`students_for`, `assignments_for`, `exams_for`) می‌گذرد و علاوه بر دکوراتور نقش (`role_required`) روی queryset اعمال می‌شود. پیوست‌های مرخصی در `private_media/` ذخیره و فقط از طریق view دارای بررسی دسترسی سرو می‌شوند. دانش‌آموز/والد فقط نمرات منتشرشده را می‌بینند.

## تست
```bash
python manage.py test
```
۲۱ تست: محاسبهٔ نمره/میانگین وزنی، ایزولهٔ داده بین کاربران، دسترسی نقش‌ها، قفل نمره، ممیزی، حذف نرم، محدودیت ورود، تغییر اجباری گذرواژه.

## ایمپورت کاربران
`/accounts/import/` (مدیر). ستون‌ها: `role, first_name, last_name, code, phone, national_id, grade, section, field, parent_phone, children`.
نقش‌ها: `student / teacher / counselor / parent`. برای دانش‌آموز با `parent_phone`، حساب والد هم ساخته و وصل می‌شود.

## پشتیبان‌گیری
`backup.sh` (PostgreSQL یا SQLite + media). نمونه cron: `0 2 * * * cd /app && ./backup.sh`

## نکات استقرار
- Tailwind، HTMX، Alpine و فونت از CDN بارگذاری می‌شوند (مناسب توسعه). برای تولید: Tailwind CLI برای build و میزبانی محلی فایل‌ها.
- `DJANGO_SETTINGS_MODULE=config.settings.prod`، پشت Nginx/HTTPS؛ مسیر `/media/` را Nginx سرو کند و `/private_media/` را **هرگز** مستقیم سرو نکنید.
- PDF کارنامه با WeasyPrint؛ در Docker فونت Vazirmatn (در صورت وجود در مخزن) نصب می‌شود. بدون WeasyPrint نسخهٔ قابل‌چاپ مرورگر برگردانده می‌شود.

## آنچه هنوز پیاده نشده / محدودیت‌ها
- ورود دومرحله‌ای (2FA) برای معلم/مدیر: پیشنهاد `django-otp` (+ `django-two-factor-auth`).
- انتخابگر تاریخ شمسی گرافیکی: ورودی تاریخ شمسی متنی (`1405/07/15`) با اعتبارسنجی فارسی است؛ ویجت گرافیکی اضافه نشده.
- بازیابی گذرواژه با ایمیل: فعلاً مدیر از ادمین (Action «بازنشانی گذرواژه») گذرواژهٔ موقت می‌دهد.
- `HomeworkSubmission` (تحویل تکلیف توسط دانش‌آموز) و خروجی PDF گزارش‌های مدیر (فقط Excel نمرات) نیست.
- ویرایش مدیر روی نمرات/حضور از همان صفحات معلم انجام می‌شود (با ثبت در لاگ)، نه صفحهٔ تأیید جدا.
- Celery راه‌اندازی شده و یک تسک نمونه (`render_report_pdf`) دارد؛ ایمپورت و PDF فعلاً همگام اجرا می‌شوند.
- تست دستی روی مرورگر انجام نشده؛ صفحات با Test Client برای همهٔ نقش‌ها ۲۰۰ برمی‌گردانند و تست‌ها پاس هستند.

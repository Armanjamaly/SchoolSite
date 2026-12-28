from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .importer import gen_password
from .models import User, StudentProfile, ParentProfile, TeacherProfile, CounselorProfile


class StudentInline(admin.StackedInline):
    model, can_delete, max_num = StudentProfile, False, 1
class ParentInline(admin.StackedInline):
    model, can_delete, max_num = ParentProfile, False, 1
class TeacherInline(admin.StackedInline):
    model, can_delete, max_num = TeacherProfile, False, 1
class CounselorInline(admin.StackedInline):
    model, can_delete, max_num = CounselorProfile, False, 1


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (('نقش و تماس', {'fields': ('role', 'phone', 'must_change_password')}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (('نقش و تماس', {'fields': ('role', 'phone', 'first_name', 'last_name')}),)
    list_display = ('username', 'get_full_name', 'role', 'phone', 'is_active')
    list_filter = ('role', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'phone')
    inlines = [StudentInline, ParentInline, TeacherInline, CounselorInline]
    actions = ['reset_password']

    @admin.action(description='بازنشانی گذرواژه (نمایش گذرواژهٔ موقت)')
    def reset_password(self, request, queryset):
        for u in queryset:
            pwd = gen_password()
            u.set_password(pwd)
            u.must_change_password = True
            u.save()
            messages.info(request, f'{u.username}: {pwd}')

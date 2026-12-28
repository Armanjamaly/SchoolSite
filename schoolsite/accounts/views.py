from django.contrib import messages
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.core.cache import cache
from django.shortcuts import render
from django.urls import reverse_lazy
from .importer import import_rows, read_rows
from .permissions import role_required
from .utils import to_ascii

MAX_FAILS, LOCK_SECONDS = 5, 900


class RateLimitedLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True

    def _key(self):
        ip = self.request.META.get('REMOTE_ADDR', '')
        return f"login:{ip}:{to_ascii(self.request.POST.get('username', '')).lower()}"

    def post(self, request, *a, **k):
        if cache.get(self._key(), 0) >= MAX_FAILS:
            form = self.get_form_class()(request)
            return self.render_to_response(self.get_context_data(form=form, locked=True), status=429)
        return super().post(request, *a, **k)

    def form_invalid(self, form):
        key = self._key()
        cache.set(key, cache.get(key, 0) + 1, LOCK_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self._key())
        return super().form_valid(form)


class ForcedPasswordChangeView(PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('portal:home')

    def form_valid(self, form):
        resp = super().form_valid(form)
        u = self.request.user
        u.must_change_password = False
        u.save(update_fields=['must_change_password'])
        messages.success(self.request, 'گذرواژه با موفقیت تغییر کرد.')
        return resp


@role_required('principal')
def import_users(request):
    ctx = {}
    if request.method == 'POST' and request.FILES.get('file'):
        try:
            rows = read_rows(request.FILES['file'])
            creds, errors = import_rows(rows)
        except Exception as e:  # noqa
            creds, errors = [], [f'خواندن فایل ممکن نشد: {e}']
        if creds:
            return render(request, 'accounts/credentials_sheet.html', {'creds': creds, 'errors': errors})
        ctx['errors'] = errors
    return render(request, 'accounts/import_users.html', ctx)

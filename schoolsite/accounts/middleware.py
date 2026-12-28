from django.shortcuts import redirect

EXEMPT = ('/accounts/', '/static/', '/admin/', '/sw.js', '/manifest.json', '/offline/')


class ForcePasswordChangeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = request.user
        if u.is_authenticated and u.must_change_password and not request.path.startswith(EXEMPT):
            return redirect('accounts:password_change')
        return self.get_response(request)

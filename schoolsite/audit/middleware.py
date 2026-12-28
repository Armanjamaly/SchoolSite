import threading

_local = threading.local()


class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _local.user = getattr(request, 'user', None)
        try:
            return self.get_response(request)
        finally:
            _local.user = None


def get_current_user():
    u = getattr(_local, 'user', None)
    return u if u is not None and u.is_authenticated else None

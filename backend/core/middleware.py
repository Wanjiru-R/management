
from .audit import set_current_user


class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        set_current_user(None)
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            set_current_user(user)
        try:
            return self.get_response(request)
        finally:
            set_current_user(None)
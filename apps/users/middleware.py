import hashlib
import secrets
from datetime import datetime
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from .models import User
from .utils.jwt import verify_token


def generate_compose_key(nickname: str, email: str, create_date: str, secret_key: str) -> str:
    """Generate compose_key using nickname, email, create_date and secret key."""
    base_string = f"{nickname}{email}{create_date}{secret_key}"
    return hashlib.sha256(base_string.encode()).hexdigest()


def generate_primary_compose(nickname: str, email: str, create_date: str) -> str:
    """Generate primary_compose using nickname, email and create_date."""
    base_string = f"{nickname}{email}{create_date}"
    return hashlib.md5(base_string.encode()).hexdigest()[:100]


def refresh_compose_key(user: User) -> str:
    """Generate a new compose_key for a user (token refresh)."""
    create_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    secret_key = secrets.token_hex(16)

    new_compose_key = generate_compose_key(
        user.nickname, user.email, create_date, secret_key
    )

    user.compose_key = new_compose_key
    user.save()
    return new_compose_key


class BearerTokenMiddleware(MiddlewareMixin):
    """
    Middleware que valida el Authorization: Bearer <JWT token>
    y añade el usuario autenticado al request.
    """
    def process_request(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')

        if not auth_header.startswith('Bearer '):
            return None  # No es un bearer token, dejar pasar (los endpoints deciden si requieren auth)

        token = auth_header[7:]  # Quitar 'Bearer '

        # Verify JWT token
        payload = verify_token(token, token_type='access')

        if not payload:
            request.user = None
            request.authenticated = False
            return None

        # Get user from database using primary_compose from token
        try:
            user = User.objects.get(primary_compose=payload['user_id'], disable=False)
            request.user = user
            request.authenticated = True
        except User.DoesNotExist:
            request.user = None
            request.authenticated = False

        return None


def require_auth(get_response):
    """
    Decorador para vistas que requieren autenticación.
    Devuelve error 401 si no hay un usuario válido en el request.
    """
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            if not getattr(request, 'authenticated', False) or not request.user:
                return JsonResponse({"error": "Unauthorized: Invalid or missing token"}, status=401)
            return get_response(request)
        return wrapper
    return decorator
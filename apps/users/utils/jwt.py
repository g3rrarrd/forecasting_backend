import jwt
from datetime import datetime, timedelta
from django.conf import settings
from django.http import JsonResponse


def generate_access_token(user: 'User') -> str:
    """
    Generate JWT access token for authenticated user.
    Token expires in 60 minutes by default.
    """
    payload = {
        'user_id': user.primary_compose,
        'email': user.email,
        'nickname': user.nickname,
        'exp': datetime.utcnow() + timedelta(minutes=60),
        'iat': datetime.utcnow(),
        'type': 'access'
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')


def generate_refresh_token(user: 'User') -> str:
    """
    Generate JWT refresh token for token renewal.
    Token expires in 24 hours by default.
    """
    payload = {
        'user_id': user.primary_compose,
        'email': user.email,
        'exp': datetime.utcnow() + timedelta(hours=24),
        'iat': datetime.utcnow(),
        'type': 'refresh'
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')


def verify_token(token: str, token_type: str = 'access') -> dict | None:
    """
    Verify and decode JWT token.
    Returns decoded payload if valid, None otherwise.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])

        if payload.get('type') != token_type:
            return None

        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def decode_token_without_verification(token: str) -> dict | None:
    """
    Decode token without verification (for error messages).
    Use only for getting token info when expired.
    """
    try:
        return jwt.decode(token, options={'verify_signature': False})
    except jwt.InvalidTokenError:
        return None

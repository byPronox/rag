from fastapi import Response

from config.settings import settings
from models.schema import User
from security.jwt_handler import create_access_token

COOKIE_ATTRIBUTES = {"httponly": True, "secure": True, "samesite": "none", "path": "/"}


def set_session_cookie(response: Response, user: User):
    access_token = create_access_token({"sub": user.email, "tv": user.token_version})
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=f"Bearer {access_token}",
        max_age=settings.SESSION_COOKIE_MAX_AGE,
        **COOKIE_ATTRIBUTES,
    )


def clear_session_cookie(response: Response):
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, **COOKIE_ATTRIBUTES)

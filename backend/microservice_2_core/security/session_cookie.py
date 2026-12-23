from fastapi import Response

from config.settings import settings

COOKIE_ATTRIBUTES = {"httponly": True, "secure": True, "samesite": "none", "path": "/"}


def set_session_cookie(response: Response, access_token: str):
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=f"Bearer {access_token}",
        max_age=settings.SESSION_COOKIE_MAX_AGE,
        **COOKIE_ATTRIBUTES,
    )


def clear_session_cookie(response: Response):
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, **COOKIE_ATTRIBUTES)

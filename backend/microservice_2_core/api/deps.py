from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from config.settings import settings
from database.accounts import find_user_by_email, find_user_config
from database.connection import get_db
from database.queries import Scope
from models.schema import User, UserCompany, UserConfig
from security.jwt_handler import decode_access_token

BEARER_PREFIX = "Bearer "

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

session_cookie = APIKeyCookie(
    name=settings.SESSION_COOKIE_NAME, scheme_name="SessionCookie", auto_error=False,
    description="Cookie HttpOnly que entrega el inicio de sesión")
bearer_token = HTTPBearer(
    scheme_name="BearerToken", bearerFormat="JWT", auto_error=False, description="El mismo token en Authorization")

DbSession = Annotated[Session, Depends(get_db)]


def verify_request_origin(request: Request):
    origin = request.headers.get("Origin")
    if origin and request.method not in SAFE_METHODS and origin not in settings.FRONTEND_URLS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Request origin not allowed.")


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_token_from_request(
    cookie: Annotated[str | None, Security(session_cookie)] = None,
    bearer: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_token)] = None,
) -> str:
    token = (cookie or "").removeprefix(BEARER_PREFIX) or (bearer.credentials if bearer else "")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return token


def get_current_user(token: Annotated[str, Depends(get_token_from_request)], db: DbSession) -> User:
    try:
        payload = decode_access_token(token)
    except JWTError as exc:
        raise _unauthorized("Could not validate credentials") from exc

    email = payload.get("sub")
    user = find_user_by_email(db, email) if email else None
    if user is None:
        raise _unauthorized("Could not validate credentials")

    if not user.is_active or user.token_version != payload.get("tv"):
        raise _unauthorized("Session expired. Please log in again.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_admin(current_user: CurrentUser) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Administrator permissions required.",
        )
    return current_user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]


def get_owned_company(company_id: str, current_user: CurrentUser, db: DbSession) -> UserCompany:
    company = db.query(UserCompany).filter(
        UserCompany.user_id == current_user.id,
        UserCompany.platform_company_id == company_id,
        UserCompany.is_active.is_(True),
    ).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found.")
    return company


OwnedCompany = Annotated[UserCompany, Depends(get_owned_company)]


def get_company_scope(company: OwnedCompany) -> Scope:
    return Scope(company.user_id, company.platform_company_id)


CompanyScope = Annotated[Scope, Depends(get_company_scope)]


def get_owned_config(current_user: CurrentUser, db: DbSession) -> UserConfig:
    config = find_user_config(db, current_user.id)
    if not config:
        raise HTTPException(status_code=404, detail="User configuration not found.")
    return config


OwnedConfig = Annotated[UserConfig, Depends(get_owned_config)]

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm

from api.deps import CurrentUser, DbSession, get_current_admin
from api.responses import ADMIN_RESPONSES, SESSION_RESPONSES
from database.accounts import create_account, find_platform, find_user_by_email, find_user_config
from models.schema import GlobalSetting
from schemas.pydantic_models import ErrorResponse, LoginResponse, MessageResponse, UserCreate, UserLoginResponse
from security.jwt_handler import verify_password
from security.session_cookie import clear_session_cookie, set_session_cookie

router = APIRouter()


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Correo o contraseña incorrectos"},
        403: {"model": ErrorResponse, "description": "Cuenta desactivada"},
    },
    summary="Iniciar sesión",
)
def login(response: Response, form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = find_user_by_email(db, form_data.username)
    if not verify_password(form_data.password, user.hashed_password if user else None):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="This account has been deactivated. Please contact your administrator.",
        )

    set_session_cookie(response, user)
    return {
        "message": "Signed in successfully.",
        "user": {"id": user.id, "email": user.email, "role": user.role, "is_active": user.is_active},
    }


@router.get(
    "/me",
    response_model=UserLoginResponse,
    responses=SESSION_RESPONSES,
    summary="Consultar el usuario autenticado",
)
def get_current_user_info(current_user: CurrentUser, db: DbSession):
    config = find_user_config(db, current_user.id)
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "api_key": config.system_api_key if config else None,
    }


@router.post("/logout", response_model=MessageResponse, summary="Cerrar sesión")
def logout(response: Response):
    clear_session_cookie(response)
    return {"message": "Signed out."}


@router.post(
    "/register",
    response_model=MessageResponse,
    responses=ADMIN_RESPONSES,
    dependencies=[Depends(get_current_admin)],
    summary="Registrar una cuenta (solo administrador)",
)
def register_user(data: UserCreate, db: DbSession):
    if find_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email is already in use.")

    platform_id = data.platform or db.query(GlobalSetting.default_platform).filter(GlobalSetting.id == 1).scalar()
    platform = find_platform(db, platform_id)
    if not platform or not platform.is_active:
        raise HTTPException(status_code=400, detail="The selected platform is not available.")

    create_account(db, data.email, data.password, data.role, platform.id)
    return {"message": "User created successfully."}

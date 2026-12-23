from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm

from api.deps import CurrentUser, DbSession
from database.accounts import create_account, find_user_by_email, find_user_config
from schemas.pydantic_models import UserCreate, UserLoginResponse
from security.jwt_handler import create_access_token, verify_password
from security.session_cookie import clear_session_cookie, set_session_cookie

router = APIRouter()


@router.post("/login", summary="Iniciar sesión")
def login(response: Response, form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = find_user_by_email(db, form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Esta cuenta ha sido desactivada. Por favor contacte al administrador.",
        )

    set_session_cookie(response, create_access_token({"sub": user.email, "tv": user.token_version}))
    return {
        "message": "Login exitoso",
        "user": {"id": user.id, "email": user.email, "role": user.role, "is_active": user.is_active},
    }


@router.get("/me", response_model=UserLoginResponse, summary="Consultar el usuario autenticado")
def get_current_user_info(current_user: CurrentUser, db: DbSession):
    config = find_user_config(db, current_user.id)
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "api_key": config.system_api_key if config else None,
    }


@router.post("/logout", summary="Cerrar sesión")
def logout(response: Response):
    clear_session_cookie(response)
    return {"message": "Sesión cerrada"}


@router.post("/register", summary="Registrar nuevo Tenant")
def register_user(data: UserCreate, db: DbSession):
    if find_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="El email ya está registrado")
    create_account(db, data.email, data.password)
    return {"message": "Usuario registrado exitosamente"}

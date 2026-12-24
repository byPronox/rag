import logging
from typing import Annotated

import requests
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session, selectinload

from api.deps import CurrentAdmin, DbSession, get_current_admin
from api.params import PageParam, RangeParam, SearchParam, UtcOffsetParam
from api.routes.auth_routes import register_user
from config.settings import settings
from database import analytics, logs
from database.accounts import (
    change_password,
    find_platform,
    find_user_config,
    is_llm_available,
    rotate_api_key,
    set_account_active,
)
from database.queries import Scope
from models.schema import AIModel, GlobalSetting, Platform, User
from schemas.pydantic_models import (
    AdminUserResponse,
    AIModelResponse,
    AIModelUpdate,
    ApiKeyResponse,
    ChatMessageLog,
    ChatSessionLog,
    GlobalSettingsResponse,
    GlobalSettingsUpdate,
    LogPage,
    MessageResponse,
    PasswordReset,
    PlatformResponse,
    PlatformUpdate,
    SearchLog,
    SystemMetricsResponse,
    SystemOverviewResponse,
    UserCreate,
)
from security.session_cookie import set_session_cookie

GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
EXCLUDED_MODEL_KEYWORDS = (
    "whisper", "tool", "orpheus", "tts", "guard", "safeguard", "compound", "allam", "embed")
KEY_HINT_CHARS = 4

logger = logging.getLogger("core.admin")
router = APIRouter(dependencies=[Depends(get_current_admin)])


def _get_settings(db: Session) -> GlobalSetting | None:
    return db.query(GlobalSetting).filter(GlobalSetting.id == 1).first()


def _settings_response(global_settings: GlobalSetting) -> dict:
    key = global_settings.groq_api_key
    return {
        "default_llm_model": global_settings.default_llm_model,
        "default_embedding_model": global_settings.default_embedding_model,
        "default_welcome_message": global_settings.default_welcome_message,
        "default_system_prompt": global_settings.default_system_prompt,
        "supreme_system_prompt": global_settings.supreme_system_prompt,
        "groq_api_key_hint": key[-KEY_HINT_CHARS:] if key else None,
        "maintenance_mode": bool(global_settings.maintenance_mode),
        "updated_at": global_settings.updated_at,
    }


@router.get("/settings", response_model=GlobalSettingsResponse, summary="Consultar la configuración global")
def get_global_settings(db: DbSession):
    return _settings_response(_get_settings(db))


@router.put("/settings", response_model=GlobalSettingsResponse, summary="Actualizar la configuración global")
def update_global_settings(data: GlobalSettingsUpdate, db: DbSession):
    global_settings = _get_settings(db)
    if data.default_llm_model != global_settings.default_llm_model and not is_llm_available(
            db, data.default_llm_model):
        raise HTTPException(status_code=400, detail="The selected language model is not available.")
    for field, value in data.model_dump(exclude={"groq_api_key"}).items():
        setattr(global_settings, field, value)
    if data.groq_api_key:
        global_settings.groq_api_key = data.groq_api_key
    db.commit()
    return _settings_response(global_settings)


def _get_user(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return user


@router.get(
    "/users",
    response_model=list[AdminUserResponse],
    summary="Listar usuarios con su plataforma, modelos y compañías",
)
def get_all_users(db: DbSession):
    platform_names = dict(db.query(Platform.id, Platform.name).all())
    model_names = dict(db.query(AIModel.id, AIModel.name).all())
    users = db.query(User).options(
        selectinload(User.config), selectinload(User.companies)).order_by(User.id).all()
    return [
        {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "platform": platform_names.get(user.config.platform) if user.config and user.role != "admin" else None,
            "llm_models": sorted({
                model_names.get(company.selected_llm_model, company.selected_llm_model)
                for company in user.companies if company.selected_llm_model
            }),
            "connected_companies": len(user.companies),
        }
        for user in users
    ]


@router.post("/users", response_model=MessageResponse, summary="Crear un usuario (tenant o administrador)")
def create_user_by_admin(data: UserCreate, db: DbSession):
    return register_user(data, db)


@router.delete("/users/{user_id}", response_model=MessageResponse, summary="Desactivar un usuario y sus compañías")
def deactivate_user(user_id: int, admin: CurrentAdmin, db: DbSession):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
    set_account_active(db, _get_user(db, user_id), False)
    return {"message": "User deactivated successfully."}


@router.post(
    "/users/{user_id}/reactivate",
    response_model=MessageResponse,
    summary="Reactivar un usuario y sus compañías",
)
def reactivate_user(user_id: int, db: DbSession):
    user = _get_user(db, user_id)
    if not user.is_active:
        set_account_active(db, user, True)
    return {"message": "User reactivated successfully."}


@router.put(
    "/users/{user_id}/password",
    response_model=MessageResponse,
    summary="Asignar una nueva contraseña a un usuario",
)
def reset_user_password(user_id: int, data: PasswordReset, response: Response, admin: CurrentAdmin, db: DbSession):
    user = _get_user(db, user_id)
    change_password(db, user, data.new_password)
    if user.id == admin.id:
        set_session_cookie(response, user)
    return {"message": "Password updated successfully."}


@router.post("/users/{user_id}/api-key", response_model=ApiKeyResponse, summary="Regenerar la API Key de un usuario")
def regenerate_user_api_key(user_id: int, db: DbSession):
    config = find_user_config(db, user_id)
    if not config:
        raise HTTPException(status_code=404, detail="User configuration not found.")
    return {"message": "API key generated successfully.", "api_key": rotate_api_key(db, config)}


def _get_platform(db: Session, platform_id: str) -> Platform:
    platform = find_platform(db, platform_id)
    if not platform:
        raise HTTPException(status_code=404, detail="Platform not found.")
    return platform


@router.get("/platforms", response_model=list[PlatformResponse], summary="Listar las plataformas de e-commerce")
def get_platforms(db: DbSession):
    default_platform = _get_settings(db).default_platform
    return [
        {
            "id": platform.id,
            "name": platform.name,
            "is_active": platform.is_active,
            "is_default": platform.id == default_platform,
        }
        for platform in db.query(Platform).order_by(Platform.name).all()
    ]


@router.put("/platforms/{platform_id}", response_model=MessageResponse, summary="Activar o desactivar una plataforma")
def update_platform_status(platform_id: str, data: PlatformUpdate, db: DbSession):
    platform = _get_platform(db, platform_id)
    if not data.is_active and platform.id == _get_settings(db).default_platform:
        raise HTTPException(status_code=400, detail="The default platform cannot be disabled.")
    platform.is_active = data.is_active
    db.commit()
    return {"message": "Platform updated successfully."}


@router.put(
    "/platforms/{platform_id}/default",
    response_model=MessageResponse,
    summary="Elegir la plataforma predeterminada",
)
def set_default_platform(platform_id: str, db: DbSession):
    platform = _get_platform(db, platform_id)
    if not platform.is_active:
        raise HTTPException(status_code=400, detail="Enable the platform before making it the default.")
    _get_settings(db).default_platform = platform.id
    db.commit()
    return {"message": "Default platform updated successfully."}


@router.get("/models", response_model=list[AIModelResponse], summary="Listar los modelos de IA registrados")
def get_all_models(db: DbSession):
    return db.query(AIModel).all()


@router.put("/models/{model_id:path}", response_model=AIModelResponse, summary="Activar o desactivar un modelo")
def update_model_status(model_id: str, data: AIModelUpdate, db: DbSession):
    model = db.query(AIModel).filter(AIModel.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")
    if not data.is_active and model.id == _get_settings(db).default_llm_model:
        raise HTTPException(status_code=400, detail="The default language model cannot be disabled.")
    model.is_active = data.is_active
    db.commit()
    db.refresh(model)
    return model


def _fetch_groq_models(api_key: str) -> list[dict]:
    try:
        response = requests.get(
            GROQ_MODELS_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            timeout=settings.GROQ_TIMEOUT_SECONDS,
        )
        if response.status_code == 401:
            raise HTTPException(status_code=502, detail="Groq rejected the API key. Update it in Global Settings.")
        response.raise_for_status()
        return response.json().get("data", [])
    except (requests.RequestException, ValueError) as exc:
        logger.warning("No se pudo consultar los modelos de Groq: %s", exc)
        raise HTTPException(status_code=502, detail="Could not connect to Groq. Please try again later.") from exc


@router.post("/models/sync", response_model=MessageResponse, summary="Registrar los modelos disponibles en Groq")
def sync_models_with_groq(db: DbSession):
    global_settings = _get_settings(db)
    if not global_settings or not global_settings.groq_api_key:
        raise HTTPException(status_code=400, detail="Groq API key is not configured. Go to Global Settings first.")

    models_added = 0
    for item in _fetch_groq_models(global_settings.groq_api_key):
        model_id = item["id"]
        if any(keyword in model_id.lower() for keyword in EXCLUDED_MODEL_KEYWORDS):
            continue
        if db.query(AIModel).filter(AIModel.id == model_id).first():
            continue
        db.add(AIModel(
            id=model_id,
            name=model_id.upper(),
            provider="Groq",
            type="llm",
            is_active=False,
            description=f"Official model {model_id} hosted on Groq.",
            context_window=item.get("context_window", 8192),
        ))
        models_added += 1

    db.commit()
    return {"message": f"Sync completed. {models_added} new models were added."}


@router.get("/metrics", response_model=SystemMetricsResponse, summary="Consultar el uso del sistema en un período")
def get_system_metrics(db: DbSession, time_range: RangeParam = "7d", utc_offset: UtcOffsetParam = 0):
    return {
        **analytics.usage_report(db, time_range, utc_offset),
        "tenant_activity": analytics.tenant_activity(db, analytics.build_period(db, time_range, utc_offset)),
    }


@router.get("/overview", response_model=SystemOverviewResponse, summary="Consultar el estado general del sistema")
def get_system_overview(db: DbSession):
    return {**analytics.platform_totals(db), "recent_activity": analytics.recent_activity(db)}


def _get_log_filters(
    db: DbSession,
    search: SearchParam,
    time_range: RangeParam = "7d",
    utc_offset: UtcOffsetParam = 0,
    user_id: int | None = None,
) -> logs.LogFilters:
    return logs.LogFilters(analytics.build_period(db, time_range, utc_offset), Scope(user_id), search)


LogFiltersParam = Annotated[logs.LogFilters, Depends(_get_log_filters)]


@router.get(
    "/logs/chats", response_model=LogPage[ChatSessionLog], summary="Listar las conversaciones de todos los tenants")
def get_chat_logs(db: DbSession, filters: LogFiltersParam, page: PageParam):
    return logs.chat_sessions(db, filters, page)


@router.get(
    "/logs/messages",
    response_model=LogPage[ChatMessageLog],
    summary="Consultar los mensajes completos de las conversaciones",
)
def get_message_logs(db: DbSession, filters: LogFiltersParam, page: PageParam, session_id: str | None = None):
    return logs.chat_messages(db, filters, page, session_id)


@router.get("/logs/searches", response_model=LogPage[SearchLog], summary="Listar las búsquedas de todos los tenants")
def get_search_logs(db: DbSession, filters: LogFiltersParam, page: PageParam, has_results: bool | None = None):
    return logs.searches(db, filters, page, has_results)

import requests
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, selectinload

from api.deps import CurrentAdmin, DbSession, get_current_admin
from api.routes.auth_routes import register_user
from config.settings import settings
from database.accounts import change_password, find_platform, find_user_config, rotate_api_key, set_account_active
from models.schema import AIModel, ChatHistory, GlobalSetting, Platform, SearchHistory, User
from schemas.pydantic_models import (
    AdminUserResponse,
    AIModelResponse,
    AIModelUpdate,
    ApiKeyResponse,
    GlobalSettingsUpdate,
    PasswordReset,
    PlatformResponse,
    PlatformUpdate,
    UserCreate,
)
from security.session_cookie import set_session_cookie

GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
EXCLUDED_MODEL_KEYWORDS = ("whisper", "tool")
TOP_RESULTS = 5

router = APIRouter(dependencies=[Depends(get_current_admin)])


def _get_settings(db: Session) -> GlobalSetting | None:
    return db.query(GlobalSetting).filter(GlobalSetting.id == 1).first()


@router.get("/settings", summary="Consultar la configuración global")
def get_global_settings(db: DbSession):
    return _get_settings(db)


@router.put("/settings", summary="Actualizar la configuración global")
def update_global_settings(data: GlobalSettingsUpdate, db: DbSession):
    global_settings = _get_settings(db)
    for field, value in data.model_dump(exclude={"groq_api_key"}).items():
        setattr(global_settings, field, value)
    if data.groq_api_key:
        global_settings.groq_api_key = data.groq_api_key
    db.commit()
    return {"message": "Global settings updated successfully."}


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


@router.post("/users", summary="Crear un usuario (tenant o administrador)")
def create_user_by_admin(data: UserCreate, db: DbSession):
    return register_user(data, db)


@router.delete("/users/{user_id}", summary="Desactivar un usuario y sus compañías")
def deactivate_user(user_id: int, admin: CurrentAdmin, db: DbSession):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
    set_account_active(db, _get_user(db, user_id), False)
    return {"message": "User deactivated successfully."}


@router.post("/users/{user_id}/reactivate", summary="Reactivar un usuario y sus compañías")
def reactivate_user(user_id: int, db: DbSession):
    user = _get_user(db, user_id)
    if not user.is_active:
        set_account_active(db, user, True)
    return {"message": "User reactivated successfully."}


@router.put("/users/{user_id}/password", summary="Asignar una nueva contraseña a un usuario")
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


@router.put("/platforms/{platform_id}", summary="Activar o desactivar una plataforma")
def update_platform_status(platform_id: str, data: PlatformUpdate, db: DbSession):
    platform = _get_platform(db, platform_id)
    if not data.is_active and platform.id == _get_settings(db).default_platform:
        raise HTTPException(status_code=400, detail="The default platform cannot be disabled.")
    platform.is_active = data.is_active
    db.commit()
    return {"message": "Platform updated successfully."}


@router.put("/platforms/{platform_id}/default", summary="Elegir la plataforma predeterminada")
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
        response.raise_for_status()
        return response.json().get("data", [])
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}") from exc


@router.post("/models/sync", summary="Registrar los modelos disponibles en Groq")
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


def _top_queries(db: Session) -> list[dict]:
    rows = db.query(
        SearchHistory.query_text,
        func.count(SearchHistory.id).label("hits"),
    ).group_by(SearchHistory.query_text).order_by(desc("hits")).limit(TOP_RESULTS).all()
    return [{"query": query, "hits": hits, "relevance": 95} for query, hits in rows]


def _user_activity(db: Session) -> list[dict]:
    rows = (
        db.query(
            User.email,
            func.count(ChatHistory.id).label("queries"),
            func.sum(ChatHistory.tokens_used).label("tokens"),
        )
        .join(ChatHistory, User.id == ChatHistory.user_id)
        .filter(ChatHistory.role == "user")
        .group_by(User.email)
        .order_by(desc("queries"))
        .limit(TOP_RESULTS)
        .all()
    )
    return [{"email": email, "queries": queries, "tokens": tokens or 0} for email, queries, tokens in rows]


@router.get("/metrics", summary="Consultar las métricas globales de uso")
def get_dashboard_metrics(db: DbSession):
    total_tokens = db.query(func.sum(ChatHistory.tokens_used)).scalar() or 0
    avg_latency_ms = db.query(func.avg(ChatHistory.latency_ms)).scalar() or 0
    return {
        "total_rag_queries": db.query(ChatHistory).filter(ChatHistory.role == "user").count(),
        "total_search_queries": db.query(SearchHistory).count(),
        "total_tokens": total_tokens,
        "avg_latency_sec": round(avg_latency_ms / 1000, 2),
        "top_queries": _top_queries(db),
        "user_activity": _user_activity(db),
    }

import requests
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from api.deps import CurrentAdmin, DbSession, get_current_admin
from config.settings import settings
from database.accounts import create_account, find_user_by_email, find_user_config, rotate_api_key
from models.schema import AIModel, ChatHistory, GlobalSetting, SearchHistory, User, UserCompany, UserConfig
from schemas.pydantic_models import AIModelResponse, AIModelUpdate, ApiKeyResponse, GlobalSettingsUpdate, UserCreate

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
    return {"message": "Configuración global actualizada"}


@router.get("/users", summary="Listar usuarios y sus compañías conectadas")
def get_all_users(db: DbSession):
    rows = db.query(User, UserConfig).outerjoin(UserConfig, User.id == UserConfig.user_id).all()
    return [
        {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.id,
            "connected_companies": db.query(UserCompany).filter(UserCompany.user_id == user.id).count(),
            "total_queries": 0,
            "total_tokens": 0,
        }
        for user, _ in rows
    ]


@router.post("/users", summary="Crear un usuario (tenant o administrador)")
def create_user_by_admin(data: UserCreate, db: DbSession):
    if find_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email is already in use.")
    create_account(db, data.email, data.password, data.role)
    return {"message": "Usuario creado exitosamente. Las compañías se sincronizarán mediante el Handshake."}


@router.delete("/users/{user_id}", summary="Desactivar un usuario y sus compañías")
def delete_user(user_id: int, admin: CurrentAdmin, db: DbSession):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta de administrador.")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    user.is_active = False
    config = find_user_config(db, user_id)
    if config:
        config.is_active = False
    for company in db.query(UserCompany).filter(UserCompany.user_id == user_id).all():
        company.is_active = False
    db.commit()
    return {"message": f"El usuario {user.email} y sus compañías han sido desactivados."}


@router.post("/users/{user_id}/api-key", response_model=ApiKeyResponse, summary="Regenerar la API Key de un usuario")
def regenerate_user_api_key(user_id: int, db: DbSession):
    config = find_user_config(db, user_id)
    if not config:
        raise HTTPException(status_code=404, detail="Configuración de usuario no encontrada")
    return {"message": "Guarda esta clave, no se volverá a mostrar", "api_key": rotate_api_key(db, config)}


@router.get("/models", response_model=list[AIModelResponse], summary="Listar los modelos de IA registrados")
def get_all_models(db: DbSession):
    return db.query(AIModel).all()


@router.put("/models/{model_id:path}", response_model=AIModelResponse, summary="Activar o desactivar un modelo")
def update_model_status(model_id: str, data: AIModelUpdate, db: DbSession):
    model = db.query(AIModel).filter(AIModel.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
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
        raise HTTPException(status_code=502, detail=f"Error conectando con Groq: {exc}") from exc


@router.post("/models/sync", summary="Registrar los modelos disponibles en Groq")
def sync_models_with_groq(db: DbSession):
    global_settings = _get_settings(db)
    if not global_settings or not global_settings.groq_api_key:
        raise HTTPException(status_code=400, detail="Groq API Key no configurada. Ve a Global Settings primero.")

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
    return {"message": f"Sincronización exitosa. Se detectaron y guardaron {models_added} modelos nuevos."}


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

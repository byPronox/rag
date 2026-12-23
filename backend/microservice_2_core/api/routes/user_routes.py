from datetime import datetime

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func

from api.deps import CurrentUser, DbSession, OwnedCompany, OwnedConfig
from database.accounts import change_password, rotate_api_key
from models.schema import AIModel, ChatHistory, ProductEmbedding, SearchHistory, UserCompany
from schemas.pydantic_models import (
    ApiKeyResponse,
    CompanyConfigResponse,
    CompanyConfigUpdate,
    CompanyResponse,
    PasswordUpdate,
)
from security.jwt_handler import verify_password
from security.session_cookie import clear_session_cookie, set_session_cookie

RECENT_ACTIVITY_LIMIT = 5
PREVIEW_CHARS = 40

router = APIRouter()


@router.get("/companies", response_model=list[CompanyResponse], summary="Listar las compañías activas del tenant")
def get_user_companies(current_user: CurrentUser, db: DbSession):
    companies = db.query(UserCompany).filter(
        UserCompany.user_id == current_user.id,
        UserCompany.is_active.is_(True),
    ).all()
    return [
        {"platform": company.platform, "company_id": company.platform_company_id, "name": company.company_name}
        for company in companies
    ]


@router.get(
    "/config/{company_id}",
    response_model=CompanyConfigResponse,
    summary="Consultar la configuración del asistente de una compañía",
)
def get_user_config(company: OwnedCompany):
    return {
        "id": company.id,
        "company_id": company.platform_company_id,
        "selected_embedding_model": company.selected_embedding_model,
        "selected_llm_model": company.selected_llm_model,
        "welcome_message": company.welcome_message,
        "system_prompt": company.system_prompt,
        "theme_color": company.theme_color,
        "chat_icon": company.chat_icon,
        "is_active": company.is_active,
    }


@router.put("/config/{company_id}", summary="Actualizar la configuración del asistente de una compañía")
def update_user_config(data: CompanyConfigUpdate, company: OwnedCompany, db: DbSession):
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(company, field, value)
    db.commit()
    return {"message": "Configuration updated successfully."}


@router.get("/models", summary="Listar los modelos de IA habilitados")
def get_user_active_models(_: CurrentUser, db: DbSession):
    return db.query(AIModel).filter(AIModel.is_active.is_(True)).all()


@router.get("/products/{company_id}", summary="Listar el catálogo vectorizado de una compañía")
def get_user_products(company_id: str, current_user: CurrentUser, db: DbSession):
    products = db.query(ProductEmbedding).filter(
        ProductEmbedding.user_id == current_user.id,
        ProductEmbedding.company_id == company_id,
    ).all()
    return [
        {
            "variant_id": product.variant_id,
            "sku": product.sku,
            "name": product.display_name,
            "description": product.description,
            "price_excluded": product.price_excluded,
            "price_included": product.price_included,
            "stock": product.stock,
            "category": product.category,
            "website_url": product.website_url,
            "image_128_url": product.image_128_url,
            "image_512_url": product.image_512_url,
            "company_id": product.company_id,
        }
        for product in products
    ]


def _preview(message: str) -> str:
    return f"{message[:PREVIEW_CHARS]}..." if len(message) > PREVIEW_CHARS else message


def _recent_activity(chats: list[ChatHistory], searches: list[SearchHistory]) -> list[dict]:
    entries = [
        ("Chat", f"User asked: '{_preview(chat.message)}'", "Resolved", chat.created_at)
        for chat in chats
    ] + [
        ("Search", f"Term: '{_preview(search.query_text)}'", "Completed", search.created_at)
        for search in searches
    ]
    entries.sort(key=lambda entry: entry[3] or datetime.min, reverse=True)
    return [
        {
            "type": kind,
            "detail": detail,
            "time": created_at.isoformat() if created_at else None,
            "status": status,
        }
        for kind, detail, status, created_at in entries[:RECENT_ACTIVITY_LIMIT]
    ]


@router.get("/dashboard-metrics/{company_id}", summary="Consultar las métricas de uso de una compañía")
def get_dashboard_metrics(company_id: str, current_user: CurrentUser, db: DbSession):
    product_scope = (ProductEmbedding.user_id == current_user.id, ProductEmbedding.company_id == company_id)
    chat_scope = (ChatHistory.user_id == current_user.id, ChatHistory.company_id == company_id)
    question_scope = (*chat_scope, ChatHistory.role == "user")
    search_scope = (SearchHistory.user_id == current_user.id, SearchHistory.company_id == company_id)

    total_products = db.query(func.count(ProductEmbedding.variant_id)).filter(*product_scope).scalar() or 0
    total_chats = db.query(func.count(ChatHistory.id)).filter(*question_scope).scalar() or 0
    total_searches = db.query(func.count(SearchHistory.id)).filter(*search_scope).scalar() or 0
    tokens_used = db.query(func.sum(ChatHistory.tokens_used)).filter(*chat_scope).scalar() or 0

    recent_chats = db.query(ChatHistory).filter(*question_scope).order_by(
        ChatHistory.created_at.desc()).limit(RECENT_ACTIVITY_LIMIT).all()
    recent_searches = db.query(SearchHistory).filter(*search_scope).order_by(
        SearchHistory.created_at.desc()).limit(RECENT_ACTIVITY_LIMIT).all()

    return {
        "total_products": total_products,
        "total_chats": total_chats,
        "total_searches": total_searches,
        "tokens_used": tokens_used,
        "recent_activity": _recent_activity(recent_chats, recent_searches),
    }


@router.get("/history/chat/{company_id}", summary="Consultar el historial de conversaciones de una compañía")
def get_chat_history(company_id: str, current_user: CurrentUser, db: DbSession):
    chats = db.query(ChatHistory).filter(
        ChatHistory.user_id == current_user.id,
        ChatHistory.company_id == company_id,
    ).order_by(ChatHistory.created_at.asc()).all()
    return [
        {
            "id": chat.id,
            "session_id": chat.session_id,
            "role": chat.role,
            "message": chat.message,
            "tokens_used": chat.tokens_used,
            "latency_ms": chat.latency_ms,
            "created_at": chat.created_at,
        }
        for chat in chats
    ]


@router.get("/history/search/{company_id}", summary="Consultar el historial de búsquedas de una compañía")
def get_search_history(company_id: str, current_user: CurrentUser, db: DbSession):
    searches = db.query(SearchHistory).filter(
        SearchHistory.user_id == current_user.id,
        SearchHistory.company_id == company_id,
    ).order_by(SearchHistory.created_at.desc()).all()
    return [
        {
            "id": search.id,
            "session_id": search.session_id,
            "query_text": search.query_text,
            "created_at": search.created_at,
        }
        for search in searches
    ]


@router.put("/settings/password", summary="Cambiar la contraseña propia")
def update_user_password(data: PasswordUpdate, response: Response, current_user: CurrentUser, db: DbSession):
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    change_password(db, current_user, data.new_password)
    set_session_cookie(response, current_user)
    return {"message": "Password updated successfully."}


@router.post("/settings/logout-all", summary="Cerrar sesión en todos los dispositivos")
def logout_all_devices(response: Response, current_user: CurrentUser, db: DbSession):
    current_user.token_version += 1
    db.commit()
    clear_session_cookie(response)
    return {"message": "Signed out of all devices."}


@router.post("/settings/api-key/regenerate", response_model=ApiKeyResponse, summary="Regenerar la API Key propia")
def regenerate_user_api_key(config: OwnedConfig, db: DbSession):
    return {"message": "API key regenerated successfully.", "api_key": rotate_api_key(db, config)}

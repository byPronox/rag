from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from api.deps import CompanyScope, CurrentUser, DbSession, OwnedCompany, OwnedConfig
from api.params import PageParam, RangeParam, SearchParam, UtcOffsetParam
from database import analytics, catalog, logs
from database.accounts import change_password, is_llm_available, rotate_api_key
from models.schema import AIModel, UserCompany
from schemas.pydantic_models import (
    AIModelResponse,
    ApiKeyResponse,
    CatalogPage,
    ChatMessageLog,
    ChatSessionLog,
    CompanyConfigResponse,
    CompanyConfigUpdate,
    CompanyMetricsResponse,
    CompanyResponse,
    LogPage,
    MessageResponse,
    PasswordUpdate,
    SearchLog,
)
from security.jwt_handler import verify_password
from security.session_cookie import clear_session_cookie, set_session_cookie

router = APIRouter()


@router.get("/companies", response_model=list[CompanyResponse], summary="Listar las compañías activas del tenant")
def get_user_companies(current_user: CurrentUser, db: DbSession):
    companies = db.query(UserCompany).filter(
        UserCompany.user_id == current_user.id,
        UserCompany.is_active.is_(True),
    ).order_by(UserCompany.company_name).all()
    return [
        {"platform": company.platform, "company_id": company.platform_company_id, "name": company.company_name}
        for company in companies
    ]


def _config_response(company: UserCompany) -> dict:
    return {
        "company_id": company.platform_company_id,
        "selected_llm_model": company.selected_llm_model,
        "welcome_message": company.welcome_message,
        "system_prompt": company.system_prompt,
        "theme_color": company.theme_color,
        "chat_icon": company.chat_icon,
    }


@router.get(
    "/config/{company_id}",
    response_model=CompanyConfigResponse,
    summary="Consultar la configuración del asistente de una compañía",
)
def get_user_config(company: OwnedCompany):
    return _config_response(company)


@router.put(
    "/config/{company_id}",
    response_model=CompanyConfigResponse,
    summary="Actualizar la configuración del asistente de una compañía",
)
def update_user_config(data: CompanyConfigUpdate, company: OwnedCompany, db: DbSession):
    changes = data.model_dump(exclude_none=True)
    model_id = changes.get("selected_llm_model", company.selected_llm_model)
    if model_id != company.selected_llm_model and not is_llm_available(db, model_id):
        raise HTTPException(status_code=400, detail="The selected language model is not available.")
    for field, value in changes.items():
        setattr(company, field, value)
    db.commit()
    return _config_response(company)


@router.get(
    "/models", response_model=list[AIModelResponse], summary="Listar los modelos de lenguaje habilitados")
def get_user_active_models(_: CurrentUser, db: DbSession):
    return db.query(AIModel).filter(
        AIModel.is_active.is_(True), AIModel.type == "llm").order_by(AIModel.name).all()


@router.get(
    "/products/{company_id}",
    response_model=CatalogPage,
    summary="Consultar el catálogo vectorizado de una compañía",
)
def get_user_products(
    scope: CompanyScope, db: DbSession, search: SearchParam, page: PageParam, in_stock: bool | None = None,
):
    return catalog.catalog_products(db, scope, page, search, in_stock)


@router.get(
    "/dashboard-metrics/{company_id}",
    response_model=CompanyMetricsResponse,
    summary="Consultar las métricas de uso de una compañía en un período",
)
def get_dashboard_metrics(
    scope: CompanyScope, db: DbSession, time_range: RangeParam = "7d", utc_offset: UtcOffsetParam = 0,
):
    return {
        **analytics.usage_report(db, time_range, utc_offset, scope),
        "catalog": catalog.catalog_summary(db, scope),
        "recent_activity": analytics.company_activity(db, scope),
    }


def _get_history_filters(
    db: DbSession,
    scope: CompanyScope,
    search: SearchParam,
    time_range: RangeParam = "30d",
    utc_offset: UtcOffsetParam = 0,
) -> logs.LogFilters:
    return logs.LogFilters(analytics.build_period(db, time_range, utc_offset, scope), scope, search)


HistoryFilters = Annotated[logs.LogFilters, Depends(_get_history_filters)]


@router.get(
    "/history/chat/{company_id}",
    response_model=LogPage[ChatSessionLog],
    summary="Listar las conversaciones de una compañía",
)
def get_chat_history(db: DbSession, filters: HistoryFilters, page: PageParam):
    return logs.chat_sessions(db, filters, page)


@router.get(
    "/history/messages/{company_id}",
    response_model=LogPage[ChatMessageLog],
    summary="Consultar los mensajes de las conversaciones de una compañía",
)
def get_message_history(db: DbSession, filters: HistoryFilters, page: PageParam, session_id: str | None = None):
    return logs.chat_messages(db, filters, page, session_id)


@router.get(
    "/history/search/{company_id}",
    response_model=LogPage[SearchLog],
    summary="Listar las búsquedas de una compañía",
)
def get_search_history(db: DbSession, filters: HistoryFilters, page: PageParam, has_results: bool | None = None):
    return logs.searches(db, filters, page, has_results)


@router.put("/settings/password", response_model=MessageResponse, summary="Cambiar la contraseña propia")
def update_user_password(data: PasswordUpdate, response: Response, current_user: CurrentUser, db: DbSession):
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if data.new_password == data.current_password:
        raise HTTPException(status_code=400, detail="The new password must be different from the current one.")
    change_password(db, current_user, data.new_password)
    set_session_cookie(response, current_user)
    return {"message": "Password updated successfully."}


@router.post("/settings/logout-all", response_model=MessageResponse, summary="Cerrar sesión en todos los dispositivos")
def logout_all_devices(response: Response, current_user: CurrentUser, db: DbSession):
    current_user.token_version += 1
    db.commit()
    clear_session_cookie(response)
    return {"message": "Signed out of all devices."}


@router.post("/settings/api-key/regenerate", response_model=ApiKeyResponse, summary="Regenerar la API Key propia")
def regenerate_user_api_key(config: OwnedConfig, db: DbSession):
    return {"message": "API key regenerated successfully.", "api_key": rotate_api_key(db, config)}

from fastapi import APIRouter, HTTPException

from api.deps import CurrentUser, DbSession, OwnedConfig
from database.accounts import find_user_config, rotate_api_key
from schemas.pydantic_models import ApiKeyResponse

router = APIRouter()


@router.get("/", response_model=ApiKeyResponse, summary="Obtener API Key actual")
def get_current_api_key(current_user: CurrentUser, db: DbSession):
    config = find_user_config(db, current_user.id)
    if not config or not config.system_api_key:
        raise HTTPException(status_code=404, detail="API Key no encontrada para este usuario.")
    return {"message": "API Key recuperada con éxito", "api_key": config.system_api_key}


@router.post("/generate", response_model=ApiKeyResponse, summary="Generar nueva API Key para Odoo/Worker")
def create_new_api_key(config: OwnedConfig, db: DbSession):
    return {"message": "Guarda esta clave, no se volverá a mostrar", "api_key": rotate_api_key(db, config)}

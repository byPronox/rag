from fastapi import APIRouter, HTTPException

from api.deps import CurrentUser, DbSession, OwnedConfig
from database.accounts import find_user_config, rotate_api_key
from schemas.pydantic_models import ApiKeyResponse

router = APIRouter()


@router.get("/", response_model=ApiKeyResponse, summary="Obtener API Key actual")
def get_current_api_key(current_user: CurrentUser, db: DbSession):
    config = find_user_config(db, current_user.id)
    if not config or not config.system_api_key:
        raise HTTPException(status_code=404, detail="API key not found for this user.")
    return {"message": "API key retrieved successfully.", "api_key": config.system_api_key}


@router.post("/generate", response_model=ApiKeyResponse, summary="Generar una nueva API Key")
def create_new_api_key(config: OwnedConfig, db: DbSession):
    return {"message": "API key generated successfully.", "api_key": rotate_api_key(db, config)}

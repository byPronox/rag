from typing import Annotated, Optional

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy import text
from sqlalchemy.orm import Session

from database.connection import get_db

DbSession = Annotated[Session, Depends(get_db)]

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="API Key del tenant")


def validate_tenant_api_key(x_api_key: Annotated[Optional[str], Security(api_key_header)], db: DbSession) -> dict:
    if not x_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API Key missing")

    tenant = db.execute(text("""
        SELECT uc.user_id FROM user_configs uc
        JOIN users u ON u.id = uc.user_id
        WHERE uc.system_api_key = :api_key AND uc.is_active = true AND u.is_active = true
    """), {"api_key": x_api_key}).fetchone()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or inactive API Key")

    global_settings = db.execute(text("""
        SELECT groq_api_key, maintenance_mode, supreme_system_prompt FROM global_settings WHERE id = 1
    """)).fetchone()
    groq_api_key, maintenance_mode, supreme_prompt = global_settings or (None, False, None)
    if maintenance_mode:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Service under maintenance")

    return {"user_id": tenant[0], "groq_api_key": groq_api_key, "supreme_prompt": supreme_prompt}


CurrentTenant = Annotated[dict, Depends(validate_tenant_api_key)]


def get_active_company(db: Session, user_id: int, company_id: str) -> dict:
    company = db.execute(text("""
        SELECT company_name, system_prompt, selected_llm_model, welcome_message, theme_color, chat_icon
        FROM user_companies
        WHERE user_id = :uid AND platform_company_id = :cid AND is_active = true
    """), {"uid": user_id, "cid": company_id}).fetchone()
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company configuration not found")
    return {
        "company_name": company[0],
        "system_prompt": company[1],
        "llm_model": company[2],
        "welcome_message": company[3],
        "theme_color": company[4],
        "chat_icon": company[5],
    }

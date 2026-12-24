from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

GLOBAL_COMPANY_ID = "global"
MAX_ID = 2_147_483_647
MAX_PRICE = 99_999_999.99
MAX_TAX = 999.99

_NO_COMPANY = {"", "none", "false"}


class PermanentError(Exception):
    pass


class PayloadError(PermanentError):
    pass


class _BasePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    api_key: Optional[str] = None
    webhook_url: Optional[str] = None
    event_ts: Optional[int] = Field(default=None, gt=0)
    saved_at: Optional[int] = Field(default=None, gt=0)


class ProductPayload(_BasePayload):
    action: Literal["create", "update", "sync"]
    variant_id: int = Field(gt=0, le=MAX_ID)
    template_id: Optional[int] = None
    sku: Optional[str] = Field(default=None, max_length=100)
    display_name: str = Field(min_length=1)
    description: Optional[str] = None
    company_id: str = GLOBAL_COMPANY_ID
    company_name: Optional[str] = Field(default=None, max_length=255)
    category: Optional[str] = Field(default=None, max_length=100)
    accessories: Optional[str] = ""
    alternatives: Optional[str] = ""
    website_url: Optional[str] = None
    image_128_url: Optional[str] = None
    image_512_url: Optional[str] = None
    image_1920_url: Optional[str] = None
    currency: Optional[str] = Field(default=None, max_length=10)
    stock: Optional[float] = None
    allow_out_of_stock_order: Optional[bool] = None
    price_excluded: Optional[float] = Field(default=None, ge=0, le=MAX_PRICE)
    price_included: Optional[float] = Field(default=None, ge=0, le=MAX_PRICE)
    tax_percent: Optional[float] = Field(default=None, ge=0, le=MAX_TAX)

    @field_validator("company_id", mode="before")
    @classmethod
    def _normalize_company_id(cls, value):
        company_id = str(value).strip()
        return GLOBAL_COMPANY_ID if company_id.lower() in _NO_COMPANY else company_id

    @field_validator("template_id", mode="before")
    @classmethod
    def _normalize_template_id(cls, value):
        template_id = str(value).strip()
        return int(template_id) if template_id.isdigit() else None


class DeletePayload(_BasePayload):
    action: Literal["delete"]
    variant_id: int = Field(gt=0, le=MAX_ID)


class Company(BaseModel):
    model_config = ConfigDict(extra="ignore", coerce_numbers_to_str=True)
    id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=255)


class SyncCompaniesPayload(_BasePayload):
    action: Literal["sync_companies"]
    companies: List[Company]


class ReconcilePayload(_BasePayload):
    action: Literal["reconcile"]
    variant_ids: List[int]
    event_ts: int = Field(gt=0)


_MODELS = {
    "create": ProductPayload,
    "update": ProductPayload,
    "sync": ProductPayload,
    "delete": DeletePayload,
    "sync_companies": SyncCompaniesPayload,
    "reconcile": ReconcilePayload,
}


def validate_payload(data):
    action = data.get("action")
    model = _MODELS.get(action) if isinstance(action, str) else None
    if model is None:
        raise PayloadError(f"Unknown action '{action}'.")
    try:
        return model.model_validate(data).model_dump(exclude_unset=True)
    except ValidationError as error:
        details = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors())
        raise PayloadError(f"Invalid payload for action '{action}': {details}") from error

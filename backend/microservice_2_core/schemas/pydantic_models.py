from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    email: str
    password: str
    role: str


class UserLoginResponse(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    api_key: str | None = None


class ApiKeyResponse(BaseModel):
    message: str
    api_key: str


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str


class GlobalSettingsUpdate(BaseModel):
    default_llm_model: str
    default_embedding_model: str
    default_welcome_message: str
    default_system_prompt: str
    supreme_system_prompt: str
    groq_api_key: str | None = None
    maintenance_mode: bool


class AIModelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider: str
    type: str
    is_active: bool
    description: str | None = None
    context_window: int | None = None
    dimensions: int | None = None


class AIModelUpdate(BaseModel):
    is_active: bool


class CompanyResponse(BaseModel):
    platform: str | None
    company_id: str
    name: str


class CompanyConfigResponse(BaseModel):
    id: int
    company_id: str
    selected_embedding_model: str | None
    selected_llm_model: str | None
    welcome_message: str | None
    system_prompt: str | None
    theme_color: str | None
    chat_icon: str | None
    is_active: bool | None


class CompanyConfigUpdate(BaseModel):
    welcome_message: str | None = None
    system_prompt: str | None = None
    selected_llm_model: str | None = None
    theme_color: str | None = None
    chat_icon: str | None = None

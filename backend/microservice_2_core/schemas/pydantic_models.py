from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

AccountEmail = Annotated[EmailStr, AfterValidator(str.lower), Field(max_length=100)]
NewPassword = Annotated[str, Field(min_length=8, max_length=72)]


class UserCreate(BaseModel):
    email: AccountEmail
    password: NewPassword
    role: Literal["admin", "user"] = "user"
    platform: str | None = None


class AdminUserResponse(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    platform: str | None
    llm_models: list[str]
    connected_companies: int


class PlatformResponse(BaseModel):
    id: str
    name: str
    is_active: bool
    is_default: bool


class PlatformUpdate(BaseModel):
    is_active: bool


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
    new_password: NewPassword


class PasswordReset(BaseModel):
    new_password: NewPassword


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


TimeRange = Literal["24h", "7d", "30d", "90d", "all"]
LogEntry = TypeVar("LogEntry")


class UsageTotals(BaseModel):
    chats: int
    conversations: int
    tokens: int
    avg_chat_latency_ms: int | None
    searches: int
    searches_without_results: int
    search_success_rate: float | None
    avg_search_latency_ms: int | None


class TimelinePoint(BaseModel):
    start: datetime
    chats: int
    searches: int
    searches_without_results: int


class QueryStats(BaseModel):
    query: str
    hits: int
    similarity: int | None


class TenantActivity(BaseModel):
    email: str
    chats: int
    searches: int
    tokens: int


class SystemMetricsResponse(BaseModel):
    range: TimeRange
    bucket: Literal["hour", "day", "week"]
    totals: UsageTotals
    previous_totals: UsageTotals | None
    timeline: list[TimelinePoint]
    top_queries: list[QueryStats]
    queries_without_results: list[QueryStats]
    tenant_activity: list[TenantActivity]


class ActivityEntry(BaseModel):
    type: Literal["chat", "search", "sync"]
    email: str
    detail: str | None
    at: datetime


class SystemOverviewResponse(BaseModel):
    active_users: int
    total_users: int
    connected_companies: int
    indexed_products: int
    active_api_keys: int
    recent_activity: list[ActivityEntry]


class ChatSessionLog(BaseModel):
    session_id: str
    user_id: int
    email: str
    company: str | None
    last_question: str | None
    messages: int
    tokens: int
    last_at: datetime


class ChatMessageLog(BaseModel):
    id: int
    session_id: str
    email: str
    company: str | None
    role: str | None
    message: str | None
    tokens: int | None
    latency_ms: int | None
    created_at: datetime


class SearchLog(BaseModel):
    id: int
    email: str
    company: str | None
    query: str | None
    results: int | None
    similarity: int | None
    latency_ms: int | None
    created_at: datetime


class LogPage(BaseModel, Generic[LogEntry]):
    total: int
    latest_at: datetime | None
    items: list[LogEntry]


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

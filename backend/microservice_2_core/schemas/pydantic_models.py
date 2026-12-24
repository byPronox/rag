from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

AccountEmail = Annotated[EmailStr, AfterValidator(str.lower), Field(max_length=100)]
NewPassword = Annotated[str, Field(min_length=8, max_length=72)]
Greeting = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)]


class ErrorResponse(BaseModel):
    detail: str


class MessageResponse(BaseModel):
    message: str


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


class SignedInUser(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool


class LoginResponse(MessageResponse):
    user: SignedInUser


class ApiKeyResponse(MessageResponse):
    api_key: str


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: NewPassword


class PasswordReset(BaseModel):
    new_password: NewPassword


class GlobalSettingsUpdate(BaseModel):
    default_llm_model: str
    default_welcome_message: Greeting
    default_system_prompt: Instructions
    supreme_system_prompt: Instructions
    groq_api_key: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    maintenance_mode: bool


class GlobalSettingsResponse(BaseModel):
    default_llm_model: str | None
    default_embedding_model: str | None
    default_welcome_message: str | None
    default_system_prompt: str | None
    supreme_system_prompt: str | None
    groq_api_key_hint: str | None
    maintenance_mode: bool
    updated_at: datetime | None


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
    clicks: int
    clicks_from_search: int
    clicks_from_chat: int


class TimelinePoint(BaseModel):
    start: datetime
    chats: int
    searches: int
    searches_without_results: int
    clicks: int


class QueryStats(BaseModel):
    query: str
    hits: int
    similarity: int | None


class ProductStats(BaseModel):
    variant_id: int
    name: str | None
    clicks: int


class TenantActivity(BaseModel):
    email: str
    chats: int
    searches: int
    clicks: int
    tokens: int


class UsageReport(BaseModel):
    range: TimeRange
    bucket: Literal["hour", "day", "week"]
    totals: UsageTotals
    previous_totals: UsageTotals | None
    timeline: list[TimelinePoint]
    top_queries: list[QueryStats]
    queries_without_results: list[QueryStats]
    top_products: list[ProductStats]


class SystemMetricsResponse(UsageReport):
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


class CatalogSummary(BaseModel):
    products: int
    indexed: int
    enriched: int
    out_of_stock: int
    last_sync_at: datetime | None


class CatalogProduct(BaseModel):
    variant_id: int
    sku: str | None
    name: str | None
    description: str | None
    price: float | None
    currency: str | None
    stock: float | None
    allow_out_of_stock_order: bool
    category: str | None
    website_url: str | None
    image_128_url: str | None
    keywords: list[str] | None
    is_indexed: bool
    is_shared: bool
    synced_at: datetime | None


class CatalogPage(BaseModel):
    total: int
    summary: CatalogSummary
    items: list[CatalogProduct]


class CompanyMetricsResponse(UsageReport):
    catalog: CatalogSummary
    recent_activity: list[ActivityEntry]


class CompanyResponse(BaseModel):
    platform: str | None
    company_id: str
    name: str


class CompanyConfigResponse(BaseModel):
    company_id: str
    selected_llm_model: str | None
    welcome_message: str | None
    system_prompt: str | None
    theme_color: str | None
    chat_icon: str | None


class CompanyConfigUpdate(BaseModel):
    welcome_message: Greeting | None = None
    system_prompt: Instructions | None = None
    selected_llm_model: str | None = None
    theme_color: Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")] | None = None
    chat_icon: Literal["Bot", "MessageSquare", "Sparkles", "Store"] | None = None

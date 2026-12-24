from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, model_validator

CompanyId = Annotated[str, Field(min_length=1, max_length=100)]


class ErrorResponse(BaseModel):
    detail: str


class MessageResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str
    embedding_model: str


class ProductResponse(BaseModel):
    variant_id: int
    sku: Optional[str] = None
    name: str
    price: float
    currency: Optional[str] = None
    stock: float
    in_stock: bool = Field(..., description="El comprador puede pedirlo, aunque no haya unidades")
    category: Optional[str] = None
    image_url: Optional[str] = None
    image_128_url: Optional[str] = None
    url: Optional[str] = None
    score: Optional[float] = None
    similarity: Optional[float] = None


class ProductCardResponse(ProductResponse):
    description: str = ""


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=300, examples=["audífonos inalámbricos"])
    company_id: CompanyId
    session_id: Optional[str] = Field(None, max_length=100)
    limit: Optional[int] = Field(None, ge=1)
    category: Optional[str] = Field(None, max_length=100)
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    in_stock_only: bool = False

    @model_validator(mode="after")
    def check_price_range(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price cannot be greater than max_price")
        return self


class SearchResponse(BaseModel):
    query: str
    count: int
    results: list[ProductResponse]


class SearchFiltersResponse(BaseModel):
    categories: list[str]
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    currency: Optional[str] = None


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, examples=["Busco unos audífonos para correr"])
    company_id: CompanyId
    reply_to_variant_id: Optional[int] = Field(
        None, ge=1, description="Producto al que responde el cliente desde su tarjeta")


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    reply_before: Optional[str] = None
    reply_after: Optional[str] = None
    products_referenced: list[ProductCardResponse]
    blocked: Optional[bool] = None
    error: Optional[str] = None


class ProductClickRequest(BaseModel):
    company_id: CompanyId
    variant_id: int = Field(..., ge=1)
    source: Literal["search", "chat"] = Field(..., description="Dónde vio el comprador el producto")
    session_id: Optional[str] = Field(None, max_length=100)


class ChatConfigResponse(BaseModel):
    company_name: str
    welcome_message: Optional[str] = None
    theme_color: Optional[str] = None
    chat_icon: Optional[str] = None

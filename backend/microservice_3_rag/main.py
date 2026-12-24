import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import chat, clicks, search
from api.schemas import ErrorResponse, HealthResponse, MessageResponse
from config.settings import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

GATEWAY_PATH = "/rag"

ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "API Key ausente, inválida o inactiva"},
    404: {"model": ErrorResponse, "description": "Compañía inexistente, desactivada o de otro tenant"},
    503: {"model": ErrorResponse, "description": "Servicio en mantenimiento"},
}

app = FastAPI(
    title="SaaS RAG - Inference & Search API",
    version="1.2.0",
    root_path=GATEWAY_PATH,
    servers=[{"url": GATEWAY_PATH}],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(search.router, prefix="/api/v1/search", tags=["Semantic Search"], responses=ERROR_RESPONSES)
app.include_router(chat.router, prefix="/api/v1/chat", tags=["Conversational Chatbot"], responses=ERROR_RESPONSES)
app.include_router(clicks.router, prefix="/api/v1/clicks", tags=["Product Clicks"], responses=ERROR_RESPONSES)


@app.get("/", response_model=MessageResponse, summary="Estado del servicio")
def read_root():
    return {"message": "Microservicio Inference API funcionando"}


@app.get("/health", response_model=HealthResponse, summary="Salud del servicio y modelo de embeddings en uso")
def health():
    return {"status": "ok", "embedding_model": settings.EMBEDDING_MODEL}

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from api.deps import verify_request_origin
from api.responses import ADMIN_RESPONSES, TENANT_RESPONSES
from api.routes import admin_routes, api_keys, auth_routes, user_routes
from config.settings import settings
from database.connection import init_db
from database.seed import seed_initial_data
from schemas.pydantic_models import MessageResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("core.main")

GATEWAY_PATH = "/core"

if not settings.FRONTEND_URLS:
    logger.warning("FRONTEND_URLS no está configurado: el panel no podrá usar la API.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Iniciando Core API...")
    init_db()
    seed_initial_data()
    yield


app = FastAPI(
    title="SaaS RAG - Core API",
    version="1.0.0",
    root_path=GATEWAY_PATH,
    servers=[{"url": GATEWAY_PATH}],
    lifespan=lifespan,
    dependencies=[Depends(verify_request_origin)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_URLS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def protect_responses(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.include_router(auth_routes.router, prefix="/api/v1/auth", tags=["Autenticación"])
app.include_router(api_keys.router, prefix="/api/v1/apikeys", tags=["API Keys"], responses=TENANT_RESPONSES)
app.include_router(admin_routes.router, prefix="/api/v1/admin", tags=["Admin"], responses=ADMIN_RESPONSES)
app.include_router(user_routes.router, prefix="/api/v1/user", tags=["Tenant User"], responses=TENANT_RESPONSES)


@app.get("/", response_model=MessageResponse, summary="Estado del servicio")
def read_root():
    return {"message": "Microservicio Core API funcionando de forma segura."}

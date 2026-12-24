import logging
import time
from dataclasses import replace

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import text

from api.deps import CurrentTenant, DbSession, get_active_company
from api.schemas import CompanyId, SearchFiltersResponse, SearchRequest, SearchResponse
from config.settings import settings
from database.connection import SessionLocal
from services.embedding_service import embedding_service
from services.pgvector_service import catalog_filters, public_product, search_params, search_products

log = logging.getLogger("rag.search")
router = APIRouter()


def save_search_history(db, user_id, request, results, latency_ms):
    try:
        db.execute(text("""
            INSERT INTO search_history
                (user_id, company_id, session_id, query_text, results_count, top_score, latency_ms)
            VALUES (:uid, :cid, :sid, :q, :count, :top, :lat)
        """), {"uid": user_id, "cid": request.company_id, "sid": request.session_id, "q": request.query.strip(),
               "count": len(results), "top": results[0]["similarity"] if results else None, "lat": latency_ms})
        db.commit()
    except Exception as exc:  # pylint: disable=broad-except
        db.rollback()
        log.warning("Could not save search history: %s", type(exc).__name__)


def save_search_history_background(user_id, request, results, latency_ms):
    with SessionLocal() as db:
        save_search_history(db, user_id, request, results, latency_ms)


@router.post("/", response_model=SearchResponse, summary="Buscar productos por significado y palabras clave")
def semantic_search(request: SearchRequest, background_tasks: BackgroundTasks, db: DbSession, tenant: CurrentTenant):
    start = time.perf_counter()
    user_id = tenant["user_id"]
    get_active_company(db, user_id, request.company_id)

    query = request.query.strip()
    if not query:
        return {"query": query, "count": 0, "results": []}

    params = search_params()
    if request.limit:
        params = replace(params, limit=min(request.limit, settings.SEARCH_MAX_LIMIT))
    filters = request.model_dump(include={"category", "min_price", "max_price", "in_stock_only"})
    vector = embedding_service.generate_vector(query)
    results = search_products(db, user_id, request.company_id, query, vector, params, filters=filters)

    latency_ms = int((time.perf_counter() - start) * 1000)
    if results or not any(filters.values()):
        background_tasks.add_task(save_search_history_background, user_id, request, results, latency_ms)
    log.info("search company=%s results=%d latency_ms=%d", request.company_id, len(results), latency_ms)
    return {"query": query, "count": len(results), "results": [public_product(product) for product in results]}


@router.get(
    "/filters",
    response_model=SearchFiltersResponse,
    summary="Consultar las categorías y el rango de precios disponibles para filtrar",
)
def get_search_filters(company_id: CompanyId, db: DbSession, tenant: CurrentTenant):
    get_active_company(db, tenant["user_id"], company_id)
    return catalog_filters(db, tenant["user_id"], company_id)

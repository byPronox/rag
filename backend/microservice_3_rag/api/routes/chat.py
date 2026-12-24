import logging
import time

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from api.deps import CurrentTenant, DbSession, get_active_company
from api.schemas import ChatConfigResponse, ChatRequest, ChatResponse, CompanyId
from config.settings import settings
from services.embedding_service import embedding_service
from services.intent import search_queries
from services.llm_service import LLMUnavailableError, compose_reply, generate_rag_response
from services.pgvector_service import chat_params, company_categories, public_product, search_products
from services.prompt_guard import is_prompt_injection
from services.ranking import best_per_product

log = logging.getLogger("rag.chat")
router = APIRouter()


@router.get("/config", response_model=ChatConfigResponse, summary="Consultar la apariencia y bienvenida del asistente")
def get_chat_config(company_id: CompanyId, db: DbSession, tenant: CurrentTenant):
    return get_active_company(db, tenant["user_id"], company_id)


def load_history(db, user_id, company_id, session_id):
    rows = db.execute(text("""
        SELECT role, message FROM chat_history
        WHERE session_id = :sid AND user_id = :uid AND company_id = :cid
        ORDER BY created_at DESC, id DESC LIMIT :limit
    """), {"sid": session_id, "uid": user_id, "cid": company_id,
           "limit": settings.CHAT_HISTORY_MESSAGES}).fetchall()
    return [(role, message) for role, message in reversed(rows)]


def save_chat_history(db, session_id, user_id, company_id, message, reply, tokens_used, latency_ms):
    try:
        db.execute(text("""
            INSERT INTO chat_history (session_id, user_id, company_id, role, message, tokens_used, latency_ms)
            VALUES (:sid, :uid, :cid, 'user', :umsg, 0, 0),
                   (:sid, :uid, :cid, 'assistant', :bmsg, :tokens, :lat)
        """), {"sid": session_id, "uid": user_id, "cid": company_id,
               "umsg": message, "bmsg": reply, "tokens": tokens_used, "lat": latency_ms})
        db.commit()
    except Exception as exc:  # pylint: disable=broad-except
        db.rollback()
        log.warning("Could not save chat history: %s", type(exc).__name__)


def retrieve_for_chat(db, user_id, company_id, message, history):
    params = chat_params()
    found = []
    for query in search_queries(message, history):
        vector = embedding_service.generate_vector(query)
        found.extend(search_products(db, user_id, company_id, query, vector, params))
    return best_per_product(found, params.limit)


@router.post(
    "/",
    response_model=ChatResponse,
    response_model_exclude_unset=True,
    summary="Conversar con el asistente de la tienda",
)
def chat_interaction(request: ChatRequest, db: DbSession, tenant: CurrentTenant):
    start = time.perf_counter()
    user_id = tenant["user_id"]
    company_id = request.company_id
    message = request.message.strip()[:settings.CHAT_MAX_MESSAGE_CHARS]
    if not message:
        raise HTTPException(status_code=422, detail="Message is empty")

    company = get_active_company(db, user_id, company_id)
    base_response = {"session_id": request.session_id, "products_referenced": []}
    if is_prompt_injection(message):
        log.warning("Blocked possible prompt injection (company=%s)", company_id)
        return {**base_response, "reply": settings.CHAT_BLOCKED_MESSAGE, "blocked": True}

    history = load_history(db, user_id, company_id, request.session_id)
    products = retrieve_for_chat(db, user_id, company_id, message, history)
    categories = company_categories(db, user_id, company_id)
    db.close()

    try:
        raw_reply, tokens_used = generate_rag_response(
            supreme_prompt=tenant["supreme_prompt"],
            tenant_prompt=company["system_prompt"],
            llm_model=company["llm_model"],
            context_products=products,
            chat_history=history,
            user_message=message,
            groq_api_key=tenant["groq_api_key"],
            categories=categories,
        )
        reply = compose_reply(raw_reply, products)
        if not reply["plain"]:
            raise LLMUnavailableError("The reply has no visible content")
    except LLMUnavailableError as exc:
        log.warning("Assistant unavailable (company=%s): %s", company_id, exc)
        return {**base_response, "reply": settings.CHAT_FALLBACK_MESSAGE, "error": "assistant_unavailable"}

    latency_ms = int((time.perf_counter() - start) * 1000)
    save_chat_history(db, request.session_id, user_id, company_id, message, reply["plain"], tokens_used, latency_ms)
    log.info("chat company=%s products=%d referenced=%d latency_ms=%d",
             company_id, len(products), len(reply["products"]), latency_ms)
    return {
        **base_response,
        "reply": reply["plain"],
        "reply_before": reply["before"],
        "reply_after": reply["after"],
        "products_referenced": [public_product(product, with_description=True) for product in reply["products"]],
    }

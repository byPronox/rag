import json
import logging
import time

import psycopg2

from config.settings import Config
from database import catalog
from database.connection import reset_db_connection, transaction
from schemas.payloads import GLOBAL_COMPANY_ID, PermanentError, validate_payload
from services import product_text
from services.embedding_service import embedding_service
from services.odoo_feedback import send_feedback_to_odoo
from services.queue_consumer import message_headers, publish

log = logging.getLogger("sync.worker")

MAX_ERROR_CHARS = 500


def process_product_message(ch, method, properties, body):
    data = {}
    try:
        data = _parse(body)
        _apply(data)
    except PermanentError as error:
        _park(ch, properties, body, data, str(error))
    except (psycopg2.OperationalError, psycopg2.InterfaceError) as error:
        reset_db_connection()
        _retry_or_park(ch, properties, body, data, f"Database unavailable: {str(error).strip()}",
                       "x-infra-retry-count", Config.INFRA_MAX_RETRIES)
    except Exception as error:  # pylint: disable=broad-except
        _retry_or_park(ch, properties, body, data, f"Processing failure: {error}",
                       "x-retry-count", Config.MAX_RETRIES)
    else:
        _log_sync_lag(data)
    ch.basic_ack(delivery_tag=method.delivery_tag)


def _parse(body):
    try:
        data = json.loads(body)
    except (TypeError, ValueError) as error:
        raise PermanentError(f"Malformed JSON: {error}") from error
    if not isinstance(data, dict):
        raise PermanentError("Payload must be a JSON object.")
    return data


def _apply(data):
    try:
        with transaction() as cur:
            _handle(cur, data)
    except (psycopg2.DataError, psycopg2.IntegrityError) as error:
        raise PermanentError(f"Data rejected by the database: {str(error).strip()}") from error


def _handle(cur, data):
    action = data.get("action")
    user_id = catalog.authenticate_tenant(cur, _text(data, "api_key"), action)
    payload = validate_payload(data)
    log.info("Processing '%s' (Tenant ID: %s)...", action, user_id)

    if action == "sync_companies":
        _sync_companies(cur, user_id, payload["companies"])
    elif action == "reconcile":
        _reconcile(cur, user_id, payload["variant_ids"], payload["event_ts"])
    elif not catalog.claim_version(cur, user_id, payload["variant_id"], payload.get("event_ts")):
        log.info("Variant %s: stale '%s' event skipped (event_ts=%s is older than the last applied).",
                 payload["variant_id"], action, payload.get("event_ts"))
    elif action == "delete":
        catalog.delete_product(cur, user_id, payload["variant_id"])
        log.info("Variant %s deleted securely.", payload["variant_id"])
    else:
        _save_product(cur, user_id, payload)


def _sync_companies(cur, user_id, companies):
    for company in companies:
        catalog.register_company(cur, user_id, company["id"], company["name"])
    log.info("Handshake complete. Tenant %s synced %d companies.", user_id, len(companies))


def _reconcile(cur, user_id, variant_ids, event_ts):
    valid_ids = sorted(set(variant_ids))
    removed = catalog.remove_orphans(cur, user_id, valid_ids, event_ts)
    log.info("Reconcile for tenant %s: %d valid variant(s) in Odoo, %d orphan(s) removed %s",
             user_id, len(valid_ids), len(removed), removed[:20])


def _save_product(cur, user_id, payload):
    variant_id = payload["variant_id"]
    company_id = payload.get("company_id", GLOBAL_COMPANY_ID)
    catalog.ensure_company(cur, user_id, company_id, payload.get("company_name"))

    name = product_text.clean_display_name(payload["display_name"])
    if not name:
        raise PermanentError("display_name is empty")

    category, description = payload.get("category"), payload.get("description")
    source_hash = product_text.compute_keywords_source_hash(name, category, description)
    stored_hash, stored_keywords, stored_source_hash = catalog.find_product(cur, user_id, variant_id)
    keywords = stored_keywords if stored_source_hash == source_hash else None
    if keywords is None:
        keywords = catalog.find_keywords(cur, user_id, source_hash)

    text = product_text.build_embedding_text(payload, name, keywords)
    content_hash = product_text.compute_content_hash(text)
    product = {
        **dict.fromkeys(("sku", "price_excluded", "price_included", "tax_percent", "currency", "stock",
                         "website_url", "image_128_url", "image_512_url", "image_1920_url", "company_name",
                         "template_id")),
        **payload,
        "user_id": user_id,
        "company_id": company_id,
        "display_name": name,
        "description": description,
        "category": category,
        "allow_out_of_stock_order": bool(payload.get("allow_out_of_stock_order")),
        "accessories": payload.get("accessories") or "",
        "alternatives": payload.get("alternatives") or "",
        "search_keywords": keywords,
        "keywords_source_hash": source_hash,
        "search_text": product_text.build_search_text(name, category, keywords),
        "content_hash": content_hash,
        "embedding_model": Config.EMBEDDING_MODEL,
    }

    if stored_hash == content_hash:
        catalog.update_product(cur, product)
        log.info("Variant %s updated (embedding reused, text and model unchanged).", variant_id)
        return

    started = time.perf_counter()
    product["embedding"] = embedding_service.generate_vector(text)
    embed_ms = (time.perf_counter() - started) * 1000
    catalog.upsert_product(cur, product)
    log.info("Variant %s embedded with %s in %.0f ms and saved securely (keywords: %s).",
             variant_id, Config.EMBEDDING_MODEL, embed_ms, "yes" if keywords else "pending")


def _retry_or_park(ch, properties, body, data, error_message, counter, max_retries):
    attempts = _header_int(properties, counter)
    if attempts >= max_retries:
        _park(ch, properties, body, data, error_message)
        return
    log.warning("[RETRY %d/%d] variant=%s: %s", attempts + 1, max_retries, data.get("variant_id"), error_message)
    _forward(ch, Config.RETRY_QUEUE_NAME, body, properties, error_message, {counter: attempts + 1})


def _park(ch, properties, body, data, error_message):
    log.error("[PARKING] variant=%s: %s", data.get("variant_id"), error_message)
    _forward(ch, Config.PARKING_QUEUE_NAME, body, properties, error_message)
    send_feedback_to_odoo(_text(data, "webhook_url"), data.get("variant_id"), error_message, _text(data, "api_key"))


def _forward(ch, queue, body, properties, error_message, extra_headers=None):
    headers = {**message_headers(properties), "x-error": error_message[:MAX_ERROR_CHARS], **(extra_headers or {})}
    publish(ch, queue, body, headers)


def _header_int(properties, name):
    try:
        return int(message_headers(properties).get(name, 0))
    except (TypeError, ValueError):
        return 0


def _text(data, key):
    value = data.get(key)
    return value if isinstance(value, str) else None


def _log_sync_lag(data):
    saved_at = data.get("saved_at") or data.get("event_ts")
    if saved_at:
        log.info("[LAG] action=%s variant=%s sync_lag_ms=%.0f", data.get("action"), data.get("variant_id"),
                 (time.time_ns() // 1000 - int(saved_at)) / 1000)

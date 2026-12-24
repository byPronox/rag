import logging
import threading

from config.settings import Config
from database import catalog
from database.connection import close_quietly, new_db_connection
from services import product_text
from services.embedding_service import embedding_service
from services.keyword_service import InvalidAnswer, ProviderUnavailable, generate_keywords_batch

log = logging.getLogger("sync.enrichment")

VARIANTS_PER_GROUP = 10


def fetch_pending_groups(cur, max_groups):
    groups = {}
    for variant_id, user_id, name, category, description in catalog.products_without_keywords(
            cur, max_groups * VARIANTS_PER_GROUP):
        source_hash = product_text.compute_keywords_source_hash(name, category, description)
        key = (user_id, source_hash)
        if key not in groups:
            if len(groups) >= max_groups:
                continue
            groups[key] = {
                "user_id": user_id,
                "source_hash": source_hash,
                "prompt": product_text.keywords_prompt(name, category, description),
                "variants": [],
            }
        groups[key]["variants"].append({
            "variant_id": variant_id, "name": name, "category": category, "description": description,
        })
    return list(groups.values())


def _enriched_variants(group, keywords):
    for variant in group["variants"]:
        text = product_text.build_embedding_text(variant, variant["name"], keywords)
        yield {
            "variant_id": variant["variant_id"],
            "user_id": group["user_id"],
            "search_keywords": keywords,
            "keywords_source_hash": group["source_hash"],
            "search_text": product_text.build_search_text(variant["name"], variant["category"], keywords),
            "embedding": embedding_service.generate_vector(text),
            "content_hash": product_text.compute_content_hash(text),
            "embedding_model": Config.EMBEDDING_MODEL,
        }


def _generate(batch, api_key):
    try:
        return generate_keywords_batch([group["prompt"] for group in batch], api_key)
    except InvalidAnswer as error:
        log.warning("Keywords batch failed (%s); %d product group(s) will be retried.", error, len(batch))
        return {}


def _enrich_batch(conn, batch, api_key):
    result = _generate(batch, api_key)
    enriched = [product for index, keywords in result.items()
                for product in _enriched_variants(batch[index], keywords)]
    with conn.cursor() as cur:
        for product in enriched:
            catalog.save_keywords(cur, product)
        for index, group in enumerate(batch):
            if index not in result:
                variant_ids = [variant["variant_id"] for variant in group["variants"]]
                catalog.count_failed_attempt(cur, group["user_id"], variant_ids)
    conn.commit()
    log.info("Keywords generated for %d/%d product group(s).", len(result), len(batch))
    return len(result)


def enrich_pending(conn, max_batches=None):
    batch_size = Config.KEYWORDS_BATCH_SIZE
    with conn.cursor() as cur:
        api_key = catalog.groq_api_key(cur)
        groups = fetch_pending_groups(cur, batch_size * (max_batches or Config.KEYWORDS_BATCHES_PER_CYCLE))
    conn.commit()
    if groups and not api_key:
        log.warning("Keywords skipped: no Groq API key in global_settings or GROQ_API_KEY.")
        return 0
    return sum(_enrich_batch(conn, groups[start:start + batch_size], api_key)
               for start in range(0, len(groups), batch_size))


def run_forever(stop_event):
    conn = None
    while not stop_event.is_set():
        try:
            if conn is None or conn.closed:
                conn = new_db_connection()
            enrich_pending(conn)
        except ProviderUnavailable as error:
            log.warning("Groq is not available, keywords continue in %ss: %s", Config.KEYWORDS_INTERVAL_SECONDS, error)
        except Exception as error:  # pylint: disable=broad-except
            log.warning("Keyword enrichment cycle failed: %s: %s", type(error).__name__, error)
            if conn is not None:
                close_quietly(conn)
            conn = None
        stop_event.wait(Config.KEYWORDS_INTERVAL_SECONDS)


def start_background_enrichment():
    stop_event = threading.Event()
    if not Config.KEYWORDS_ENABLED:
        log.info("Keyword enrichment disabled (KEYWORDS_ENABLED=false).")
        return stop_event
    threading.Thread(target=run_forever, args=(stop_event,), name="keyword-enrichment", daemon=True).start()
    log.info("Keyword enrichment running every %ss with %s.",
             Config.KEYWORDS_INTERVAL_SECONDS, Config.KEYWORDS_LLM_MODEL)
    return stop_event

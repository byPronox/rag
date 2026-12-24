from config.settings import settings
from services.embedding_service import embedding_service
from services.intent import (
    accepted_offer, asks_about_shown_products, asks_for_new_products, has_topic, is_follow_up, is_open_request,
    is_small_talk, search_queries,
)
from services.pgvector_service import (
    chat_params, mentioned_products, quoted_products, search_products, suggested_products,
)
from services.ranking import best_per_product, product_key

QUOTED, VARIANT, SHOWN, SUGGESTED = "quoted", "variant", "shown", "suggested"
RELATED_TO_QUOTED = 3


def _with_origin(products, origin):
    return [{**product, "origin": origin} for product in products]


def _without(products, excluded):
    keys = {product_key(product) for product in excluded}
    return [product for product in products if product_key(product) not in keys]


def _search(scope, queries):
    params = chat_params()
    found = []
    for query in queries:
        found.extend(search_products(*scope, query, embedding_service.generate_vector(query), params))
    return best_per_product(found, params.limit)


def _suggest(scope, excluded, limit):
    keys = list({product_key(product) for product in excluded})
    suggested = suggested_products(*scope, keys, limit) or suggested_products(*scope, [], limit)
    return _with_origin(suggested, SUGGESTED)


def _retrieve_quoted(scope, quoted, message):
    related = _search(scope, [f"{quoted[0]['name']} {message}"])
    return [*_with_origin(quoted[:1], QUOTED), *_with_origin(quoted[1:], VARIANT),
            *_without(related, quoted)[:RELATED_TO_QUOTED]]


def retrieve_for_chat(db, user_id, company_id, message, history, reply_to=None):
    scope = (db, user_id, company_id)
    quoted = quoted_products(*scope, reply_to) if reply_to else []
    if quoted:
        return _retrieve_quoted(scope, quoted, message)

    offer = accepted_offer(message, history)
    if is_small_talk(message) and not offer:
        return []

    mentions = mentioned_products(*scope, [content for _, content in history]) if history else []
    already_shown = [product for products in mentions for product in products]
    latest = _with_origin(mentions[0], SHOWN) if mentions else []
    found = _search(scope, search_queries(message, history))
    request = offer or message
    limit = settings.CHAT_MAX_PRODUCTS

    if asks_for_new_products(request) or is_open_request(request):
        found = _without(found, already_shown)
        if not has_topic(request) and len(found) < limit:
            found += _suggest(scope, [*already_shown, *found], limit - len(found))
    elif offer or asks_about_shown_products(message):
        found = [*latest, *_without(found, latest)]
    elif is_follow_up(message):
        found = [*found, *_without(latest, found)]
    return (found or _suggest(scope, already_shown, limit))[:settings.CHAT_CONTEXT_PRODUCTS]

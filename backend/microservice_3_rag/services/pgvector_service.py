from sqlalchemy import text

from config.settings import settings
from services.ranking import RankingParams, rank_products
from services.text_utils import clean_description, content_tokens

MIN_LEXICAL_CHARS = 3
MIN_FUZZY_CHARS = 4

_TENANT_CATALOG = "user_id = :user_id AND company_id IN (:company_id, 'global')"

_CANDIDATE_COLUMNS = """
    variant_id, template_id, sku, display_name, description, price_included, currency, stock,
    category, website_url, image_512_url, company_id, search_keywords, image_128_url,
    1 - (embedding <=> CAST(:vector AS vector)) AS similarity
"""

_MATCHED_WORDS = """
    (SELECT count(*) FROM unnest(CAST(:patterns AS text[])) AS w(pattern) WHERE search_text LIKE w.pattern)
"""


def _params(min_similarity, relative_margin, limit):
    return RankingParams(
        min_similarity=min_similarity,
        relative_margin=relative_margin,
        limit=limit,
        name_weight=settings.SEARCH_NAME_WEIGHT,
        category_weight=settings.SEARCH_CATEGORY_WEIGHT,
        keyword_weight=settings.SEARCH_KEYWORD_WEIGHT,
        out_of_stock_penalty=settings.SEARCH_OUT_OF_STOCK_PENALTY,
    )


def search_params():
    return _params(settings.SEARCH_MIN_SIMILARITY, settings.SEARCH_RELATIVE_MARGIN, settings.SEARCH_DEFAULT_LIMIT)


def chat_params():
    return _params(settings.CHAT_MIN_SIMILARITY, settings.CHAT_RELATIVE_MARGIN, settings.CHAT_MAX_PRODUCTS)


def _build_filters(filters):
    clauses, values = [], {}
    if filters.get("category"):
        clauses.append("lower(category) = lower(:category)")
        values["category"] = filters["category"]
    if filters.get("min_price") is not None:
        clauses.append("price_included >= :min_price")
        values["min_price"] = filters["min_price"]
    if filters.get("max_price") is not None:
        clauses.append("price_included <= :max_price")
        values["max_price"] = filters["max_price"]
    if filters.get("in_stock_only"):
        clauses.append("stock > 0")
    return "".join(f" AND {clause}" for clause in clauses), values


def _lexical_condition(has_fuzzy_tokens):
    condition = "search_text LIKE ANY(CAST(:patterns AS text[]))"
    if has_fuzzy_tokens:
        condition = (f"({condition} OR EXISTS (SELECT 1 FROM unnest(CAST(:fuzzy_tokens AS text[])) AS q(token) "
                     f"WHERE word_similarity(q.token, search_text) >= :fuzzy_threshold))")
    return condition


def _candidate(row):
    return {
        "variant_id": row[0],
        "template_id": row[1],
        "sku": row[2],
        "name": row[3],
        "description": row[4],
        "price": float(row[5] or 0),
        "currency": row[6],
        "stock": float(row[7] or 0),
        "category": row[8],
        "url": row[9],
        "image_url": row[10],
        "company_id": row[11],
        "keywords": list(row[12] or []),
        "image_128_url": row[13],
        "similarity": float(row[14]),
    }


def fetch_candidates(db, user_id, company_id, query, query_vector, filters=None, candidates=None):
    extra_where, filter_values = _build_filters(filters or {})
    where = f"{_TENANT_CATALOG} AND embedding_model = :embedding_model AND embedding IS NOT NULL{extra_where}"
    tokens = content_tokens(query)
    patterns = [f"%{token}%" for token in tokens if len(token) >= MIN_LEXICAL_CHARS]
    fuzzy_tokens = [token for token in tokens if len(token) >= MIN_FUZZY_CHARS]

    select = f"SELECT {_CANDIDATE_COLUMNS} FROM product_embeddings WHERE {where}"
    sql = f"({select} ORDER BY embedding <=> CAST(:vector AS vector) LIMIT :candidates)"
    if patterns:
        sql += (f" UNION ({select} AND {_lexical_condition(bool(fuzzy_tokens))} "
                f"ORDER BY {_MATCHED_WORDS} DESC, embedding <=> CAST(:vector AS vector) LIMIT :lexical_candidates)")

    rows = db.execute(text(sql), {
        "user_id": user_id,
        "company_id": company_id,
        "embedding_model": settings.EMBEDDING_MODEL,
        "vector": str(list(query_vector)),
        "candidates": candidates or settings.SEARCH_CANDIDATES,
        "lexical_candidates": settings.SEARCH_LEXICAL_CANDIDATES,
        "patterns": patterns,
        "fuzzy_tokens": fuzzy_tokens,
        "fuzzy_threshold": settings.SEARCH_FUZZY_THRESHOLD,
        **filter_values,
    }).fetchall()
    return [_candidate(row) for row in rows]


def search_products(db, user_id, company_id, query, query_vector, params, filters=None):
    candidates = fetch_candidates(db, user_id, company_id, query, query_vector, filters)
    return rank_products(query, candidates, params)


def public_product(product, with_description=False):
    stock = product.get("stock") or 0.0
    data = {
        "variant_id": product["variant_id"],
        "sku": product.get("sku"),
        "name": (product.get("name") or "").strip(),
        "price": product.get("price", 0.0),
        "currency": product.get("currency"),
        "stock": stock,
        "in_stock": stock > 0,
        "category": product.get("category"),
        "image_url": product.get("image_url"),
        "image_128_url": product.get("image_128_url") or product.get("image_url"),
        "url": product.get("url"),
        "score": product.get("score"),
        "similarity": product.get("similarity"),
    }
    if with_description:
        data["description"] = clean_description(product.get("description"), settings.CHAT_DETAIL_DESCRIPTION_CHARS)
    return data


def company_categories(db, user_id, company_id, limit=30):
    rows = db.execute(text(f"""
        SELECT category FROM product_embeddings
        WHERE {_TENANT_CATALOG} AND category IS NOT NULL AND category <> '' AND stock > 0
        GROUP BY category ORDER BY count(*) DESC, category LIMIT :limit
    """), {"user_id": user_id, "company_id": company_id, "limit": limit}).fetchall()
    return [row[0] for row in rows]


def catalog_filters(db, user_id, company_id):
    prices = db.execute(text(f"""
        SELECT currency, min(price_included), max(price_included) FROM product_embeddings
        WHERE {_TENANT_CATALOG} AND price_included > 0
        GROUP BY currency ORDER BY count(*) DESC LIMIT 1
    """), {"user_id": user_id, "company_id": company_id}).fetchone()
    currency, min_price, max_price = prices or (None, None, None)
    return {
        "categories": company_categories(db, user_id, company_id),
        "min_price": min_price,
        "max_price": max_price,
        "currency": currency,
    }

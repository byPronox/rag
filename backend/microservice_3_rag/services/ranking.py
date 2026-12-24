from dataclasses import dataclass
from functools import lru_cache

from services.text_utils import content_tokens, tokens_match


@dataclass(frozen=True)
class RankingParams:
    min_similarity: float
    relative_margin: float
    limit: int
    name_weight: float = 0.30
    category_weight: float = 0.10
    keyword_weight: float = 0.30
    out_of_stock_penalty: float = 0.05
    strong_ratio: float = 0.6
    fuzzy: bool = True


@lru_cache(maxsize=8192)
def _field_tokens(field):
    return frozenset(content_tokens(field))


def coverage(query_tokens, text_tokens, fuzzy=False):
    if not query_tokens or not text_tokens:
        return 0.0
    hits = sum(1 for q in query_tokens if q in text_tokens or any(tokens_match(q, t, fuzzy) for t in text_tokens))
    return hits / len(query_tokens)


def product_key(product):
    return product.get("template_id") or -product["variant_id"]


def is_available(product):
    return (product.get("stock") or 0) > 0 or bool(product.get("allow_out_of_stock_order"))


def _preference(product):
    return product["score"], is_available(product), product.get("stock") or 0


def best_per_product(products, limit):
    best = {}
    for product in products:
        key = product_key(product)
        if key not in best or _preference(product) > _preference(best[key]):
            best[key] = product
    return sorted(best.values(), key=lambda p: p["score"], reverse=True)[:limit]


def rank_products(query, candidates, params):
    if not candidates:
        return []
    query_tokens = content_tokens(query)
    best_similarity = max(float(product["similarity"]) for product in candidates)
    semantic_floor = max(params.min_similarity, best_similarity - params.relative_margin)

    scored = []
    for product in candidates:
        similarity = float(product["similarity"])
        name_ratio, category_ratio, keyword_ratio = (
            coverage(query_tokens, _field_tokens(field), params.fuzzy)
            for field in (product.get("name"), product.get("category"), " ".join(product.get("keywords") or []))
        )
        strong_lexical = max(name_ratio, category_ratio, keyword_ratio) >= params.strong_ratio
        if similarity < semantic_floor and not strong_lexical:
            continue

        score = (similarity + params.name_weight * name_ratio ** 2
                 + params.category_weight * category_ratio ** 2 + params.keyword_weight * keyword_ratio ** 2)
        if not is_available(product):
            score -= params.out_of_stock_penalty
        scored.append({**product, "similarity": round(similarity, 4), "score": round(score, 4)})

    return best_per_product(scored, params.limit)

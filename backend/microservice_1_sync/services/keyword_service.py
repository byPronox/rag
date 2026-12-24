import json
import logging
import re

from groq import (
    APIConnectionError, AuthenticationError, Groq, InternalServerError, NotFoundError, PermissionDeniedError,
    RateLimitError,
)

from config.settings import Config

log = logging.getLogger("sync.keywords")

PROMPT = """You improve an e-commerce search engine. Customers search with their own words, which are \
often different from the product name. For EACH product, give the OTHER names people use for its \
generic type.

For each product return:
- "synonyms_es": up to 8 different Spanish names for the same type of product, including regional words \
used in Latin America (Mexico, Colombia, Ecuador, Peru, Argentina, Chile, Venezuela, Caribbean).
- "synonyms_en": up to 5 different English names for the same type of product.
- "uses": up to 3 very short phrases (2-4 words, in the language of the product name) describing what \
the customer needs it for.

Rules:
- Each item must be a genuinely DIFFERENT word, not the product name with extra words.
- No sizes, capacities, colors, materials, specs, model numbers, country names or marketing words.
- Only brands that appear in the product name or description.
- If a product has no common synonyms, return fewer items. Never invent unrelated product types.

Example for "Cubo de basura con pedal 12L":
{{"id": "0", "synonyms_es": ["basurero", "caneca de basura", "papelera", "tacho de basura", "bote de basura", \
"zafacón", "cesto de basura", "tarro de basura"], "synonyms_en": ["trash can", "garbage bin", "waste bin", \
"dustbin"], "uses": ["tirar la basura", "basura de cocina"]}}

Return only JSON: {{"products": [{{"id": "...", "synonyms_es": [], "synonyms_en": [], "uses": []}}]}}

Products:
{products}"""


_PROVIDER_ERRORS = (
    APIConnectionError, AuthenticationError, InternalServerError, NotFoundError, PermissionDeniedError,
)


class ProviderUnavailable(Exception):
    pass


class RateLimited(ProviderUnavailable):
    pass


class InvalidAnswer(Exception):
    pass


def clean_keywords(raw, product_name, limit=None):
    limit = limit or Config.KEYWORDS_MAX_PER_PRODUCT
    name = (product_name or "").strip().lower()
    keywords = {}
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, str):
            continue
        keyword = re.sub(r"\s+", " ", item.strip().lower().strip(".,;:\"'"))
        if keyword and keyword != name and not keyword.isdigit() and len(keyword) <= 40 and len(keyword.split()) <= 4:
            keywords[keyword] = True
    return list(keywords)[:limit]


def _format_products(products):
    return "\n".join(json.dumps({
        "id": str(index),
        "name": product["name"],
        "category": product.get("category") or "",
        "description": product.get("description") or "",
    }, ensure_ascii=False) for index, product in enumerate(products))


def _ask_llm(products, api_key):
    client = Groq(api_key=api_key, timeout=Config.KEYWORDS_TIMEOUT_SECONDS, max_retries=0)
    options = {}
    if Config.KEYWORDS_LLM_MODEL.startswith("openai/gpt-oss"):
        options["extra_body"] = {"reasoning_effort": "low", "include_reasoning": False}
    try:
        completion = client.chat.completions.create(
            model=Config.KEYWORDS_LLM_MODEL,
            temperature=0.2,
            max_tokens=400 * len(products) + 200,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": PROMPT.format(products=_format_products(products))}],
            **options,
        )
        return json.loads(completion.choices[0].message.content or "{}").get("products")
    except RateLimitError as error:
        raise RateLimited(str(error)) from error
    except _PROVIDER_ERRORS as error:
        raise ProviderUnavailable(f"{type(error).__name__}: {error}") from error
    except Exception as error:  # pylint: disable=broad-except
        raise InvalidAnswer(f"{type(error).__name__}: {error}") from error


def generate_keywords_batch(products, api_key):
    items = _ask_llm(products, api_key)
    result = {}
    for item in items if isinstance(items, list) else []:
        index = str(item.get("id", "")) if isinstance(item, dict) else ""
        if not index.isdigit() or int(index) >= len(products):
            continue
        suggestions = [keyword for key in ("synonyms_es", "synonyms_en", "uses") for keyword in (item.get(key) or [])]
        keywords = clean_keywords(suggestions, products[int(index)]["name"])
        if keywords:
            result[int(index)] = keywords
    return result

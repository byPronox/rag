import hashlib
import re
import unicodedata

from config.settings import Config

KEYWORDS_DESCRIPTION_CHARS = 400


def clean_display_name(raw_name):
    return re.sub(r"^\[.*?\]\s*", "", raw_name or "")


def strip_html(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def clean_description(raw, max_chars=None):
    max_chars = max_chars or Config.EMBED_DESCRIPTION_CHARS
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = re.split(r"(?i)\b(especificaciones|specifications)\b", text, maxsplit=1)[0]
    text = re.sub(r"[*•●▪◦_#`]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .:-")
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0]
    return text


def normalize_search_text(text):
    decomposed = unicodedata.normalize("NFKD", text or "")
    plain = "".join(char for char in decomposed if not unicodedata.combining(char)).lower()
    return re.sub(r"[^a-z0-9]+", " ", plain).strip()


def build_search_text(name, category, keywords=None):
    return normalize_search_text(" ".join([name or "", category or "", *(keywords or [])]))


def keywords_base_name(name):
    return re.sub(r"\s*\([^()]*\)\s*$", "", name or "").strip()


def keywords_prompt(name, category, description):
    return {
        "name": keywords_base_name(name),
        "category": category,
        "description": clean_description(description, KEYWORDS_DESCRIPTION_CHARS),
    }


def compute_keywords_source_hash(name, category, description):
    prompt = keywords_prompt(name, category, description)
    return _sha256(f"{prompt['name']}|{category or ''}|{prompt['description']}")


def compute_content_hash(text_to_embed):
    return _sha256(f"{Config.EMBEDDING_MODEL}|{Config.EMBED_TEXT_VERSION}|{text_to_embed}")


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_embedding_text(data, name, keywords=None):
    if Config.EMBED_TEXT_VERSION == "v1":
        return _text_v1(data, name)
    if Config.EMBED_TEXT_VERSION == "v2":
        return _text_v2(data, name)
    return _text_v4(data, name, keywords if Config.EMBED_TEXT_VERSION == "v4" else None)


def _text_v1(data, name):
    currency = data.get("currency", "USD")
    return (
        f"Company: {data.get('company_name', '')}. "
        f"Product: {name}. Category: {data.get('category', '')}. "
        f"Price: {data.get('price_included', 0)} {currency} "
        f"(Final price including {data.get('tax_percent', 0)}% tax). "
        f"Base price without tax is {data.get('price_excluded', 0)} {currency}. "
        f"Description: {data.get('description', '')}. "
        f"Accessories for this product: {data.get('accessories', 'None')}. "
        f"Alternative products: {data.get('alternatives', 'None')}."
    )


def _text_v2(data, name):
    parts = [
        f"Product: {name}.",
        f"Category: {data.get('category') or ''}.",
        f"Description: {strip_html(data.get('description'))}.",
    ]
    if data.get("accessories"):
        parts.append(f"Accessories for this product: {data['accessories']}.")
    if data.get("alternatives"):
        parts.append(f"Alternative products: {data['alternatives']}.")
    return " ".join(parts)


def _text_v4(data, name, keywords):
    parts = [name, data.get("category"), ", ".join(keywords or [])]
    description = clean_description(data.get("description"))
    if description.lower() != name.lower():
        parts.append(description)
    return " ".join(f"{part}." for part in parts if part)

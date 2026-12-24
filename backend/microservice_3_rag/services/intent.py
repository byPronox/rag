import re

from services.text_utils import content_tokens, normalize_text

_SMALL_TALK = {
    "hola", "holi", "buenas", "buenos", "buen", "dias", "tardes", "noches", "saludos", "hey", "hi", "hello",
    "gracias", "muchas", "mil", "thanks", "thank", "ok", "okay", "vale", "listo", "perfecto", "genial",
    "chao", "adios", "bye", "hasta", "luego", "pronto", "que", "tal", "como", "estas", "esta", "good",
    "morning", "afternoon", "evening", "you", "are", "how", "si", "no", "claro", "dale", "bien", "super",
    "yes", "yeah", "sure", "please", "por", "favor", "bueno",
    "te", "va", "van", "todo", "ti", "vos", "andas", "anda", "amigo", "amiga", "amigos", "jaja", "jajaja", "encantado",
    "there", "what", "s", "up", "it", "going", "nice", "to", "meet", "welcome",
    "me", "puedes", "podrias", "ayuda", "ayudas", "ayudar", "ayudarme", "can", "help", "quien", "eres", "who",
}

_AFFIRMATIONS = {"si", "claro", "dale", "ok", "okay", "vale", "listo", "bueno", "yes", "yeah", "sure"}
_AFFIRMATION_FILLERS = {"por", "favor", "please", "perfecto", "genial", "super", "bien", "gracias", "thanks"}

_CONNECTORS = {"y", "e", "pero", "tambien", "and", "but", "also"}

_REFERENCES = {
    "ese", "esa", "eso", "esos", "esas", "otro", "otra", "otros", "otras", "mismo", "misma", "mismos", "mismas",
    "otto", "otta", "it", "that", "those", "other", "others", "another", "same", "cheaper",
}
_NEW = {
    "otro", "otra", "otros", "otras", "otto", "otta", "other", "others", "another", "else", "aparte", "ademas",
    "diferente", "diferentes", "distinto", "distinta", "distintos", "distintas", "different",
}
_NEAR_REFERENCES = {"este", "esta", "esto", "estos", "estas", "this", "these", "en", "in"}
_OBJECT_PRONOUNS = {"lo", "la", "los", "las"}
_ARTICLES = {"el", "la", "los", "las", "the"}

_ATTRIBUTES = {
    "color", "colores", "talla", "tallas", "tamano", "tamanos", "precio", "precios", "cuesta", "cuestan", "cuanto",
    "cuanta", "cuantos", "cuantas", "vale", "valen", "price", "size", "much", "many", "cost", "how", "barato",
    "barata", "baratos", "baratas", "economico", "economica", "economicos", "economicas", "mas", "stock",
    "unidades", "unidad", "disponible", "disponibles", "disponibilidad", "quedan", "queda", "detalle", "detalles",
    "informacion", "info",
    "caracteristicas", "medidas", "link", "enlace", "foto", "fotos", "imagen", "details", "available", "photo",
}

_REQUEST_VERBS = {
    "busco", "buscando", "buscamos", "necesito", "necesitamos", "quiero", "queremos", "quisiera", "tienes", "tienen",
    "tiene", "hay", "venden", "vendes", "vende", "ofreces", "ofrecen", "looking", "need", "want", "have", "sell",
    "show", "recommend", "suggest",
}
_REQUEST_FORMS = re.compile(r"(?:recomi?end|suger|sugier|suggest|muestra|mostrar|ensena)\w*")
_GENERIC = {
    "lista", "listado", "list", "opcion", "opciones", "option", "options", "catalogo", "catalog", "articulo",
    "articulos", "item", "items", "products", "product", "idea", "ideas", "tienda", "store", "novedades", "variedad",
    "dame", "dime", "ver", "solo", "solamente", "only", "just", "more", "give", "see", "porfa", "porfis", "plis",
    "favorito", "favoritos", "mejor", "mejores", "best", "vendido", "vendidos", "popular", "populares", "todo", "todos",
    "varios", "varias", "several", "few", "ahi", "ahora", "quieres", "gustaria", "te",
}
_NOT_A_TOPIC = _REFERENCES | _NEW | _ATTRIBUTES | _REQUEST_VERBS | _GENERIC
_POINTS_TO_PRODUCT = re.compile(
    r"(?:(?:muestra|ensena|manda|envia|pasa|da|explica)me|comprar|llevar|ver|pedir|mostrar|usar)l[oa]s?")

_QUESTION = re.compile(r"[^.!?¿\n]+\?")


def is_small_talk(message):
    words = normalize_text(message).split()
    return bool(words) and len(words) <= 6 and all(word in _SMALL_TALK for word in words)


def is_affirmation(message):
    words = normalize_text(message).split()
    return any(word in _AFFIRMATIONS for word in words) and all(
        word in _AFFIRMATIONS | _AFFIRMATION_FILLERS for word in words)


def _is_request(word):
    return word in _REQUEST_VERBS or bool(_REQUEST_FORMS.fullmatch(word))


def _topic(words):
    relevant = (word for word in words if word not in _NOT_A_TOPIC and not word.isdigit()
                and not _is_request(word) and not _POINTS_TO_PRODUCT.fullmatch(word))
    return content_tokens(" ".join(relevant))


def has_topic(message):
    return bool(_topic([word for word in normalize_text(message).split() if word not in _SMALL_TALK]))


def asks_for_new_products(message):
    words = normalize_text(message).split()
    for previous, word, following in zip(["", *words], words, [*words[1:], ""]):
        if word in _NEW and previous not in _ARTICLES and following not in _ATTRIBUTES:
            return True
        if word in {"mas", "more"} and (not following or following in _GENERIC | {"producto", "productos"}):
            return True
    return False


def asks_about_shown_products(message):
    words = normalize_text(message).split()
    return not has_topic(message) and any(
        word in _REFERENCES | _ATTRIBUTES or _POINTS_TO_PRODUCT.fullmatch(word) for word in words)


def is_open_request(message):
    return not (has_topic(message) or is_small_talk(message) or asks_about_shown_products(message))


def _refers_to_previous(words):
    if words[0] in _CONNECTORS or any(word in _REFERENCES for word in words):
        return True
    if words[0] in _OBJECT_PRONOUNS and words[1:2] and words[1] in _REQUEST_VERBS:
        return True
    return any(verb in _REQUEST_VERBS and following in _NEAR_REFERENCES
               for verb, following in zip(words, words[1:]))


def is_follow_up(message, max_content_tokens=3):
    words = normalize_text(message).split()
    if not words:
        return False
    topic = _topic(words)
    if any(_is_request(word) for word in words) and not _refers_to_previous(words):
        return not topic
    return len(topic) <= max_content_tokens


def _last_question(history):
    if not history or history[-1][0] != "assistant":
        return None
    questions = _QUESTION.findall(history[-1][1])
    return questions[-1].strip() if questions else None


def _previous_topic(history):
    topics = []
    for role, content in reversed(history):
        if role == "user" and has_topic(content):
            topics.insert(0, content)
            if not _refers_to_previous(normalize_text(content).split()):
                break
    return " ".join(topics)


def accepted_offer(message, history):
    return _last_question(history) if is_affirmation(message) else None


def search_queries(message, history):
    previous = _previous_topic(history)
    if is_small_talk(message):
        offer = accepted_offer(message, history)
        return [query for query in (previous, offer) if query and has_topic(query)] if offer else []
    if not has_topic(message):
        return [previous] if previous else []
    if previous and is_follow_up(message):
        return [message, f"{previous} {message}"]
    return [message]

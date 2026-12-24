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
    "it", "that", "those", "other", "others", "another", "same", "cheaper",
}
_NEAR_REFERENCES = {"este", "esta", "esto", "estos", "estas", "this", "these", "en", "in"}
_OBJECT_PRONOUNS = {"lo", "la", "los", "las"}

_ATTRIBUTES = {
    "color", "colores", "talla", "tallas", "tamano", "tamanos", "precio", "precios", "cuesta", "cuestan", "cuanto",
    "cuantos", "vale", "valen", "price", "size", "much", "many", "cost", "how", "barato", "barata", "baratos",
    "baratas", "economico", "economica", "economicos", "economicas", "mas",
}

_REQUEST_VERBS = {
    "busco", "buscando", "buscamos", "necesito", "necesitamos", "quiero", "queremos", "quisiera", "tienes", "tienen",
    "tiene", "hay", "venden", "vendes", "muestrame", "recomiendame", "looking", "need", "want", "have", "sell", "show",
}
_NOT_A_TOPIC = _REFERENCES | _ATTRIBUTES | _REQUEST_VERBS

_QUESTION = re.compile(r"[^.!?¿\n]+\?")


def is_small_talk(message):
    words = normalize_text(message).split()
    return bool(words) and len(words) <= 6 and all(word in _SMALL_TALK for word in words)


def is_affirmation(message):
    words = normalize_text(message).split()
    return any(word in _AFFIRMATIONS for word in words) and all(
        word in _AFFIRMATIONS | _AFFIRMATION_FILLERS for word in words)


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
    topic = content_tokens(" ".join(word for word in words if word not in _NOT_A_TOPIC))
    if any(word in _REQUEST_VERBS for word in words) and not _refers_to_previous(words):
        return not topic
    return len(topic) <= max_content_tokens


def _last_question(history):
    if not history or history[-1][0] != "assistant":
        return None
    questions = _QUESTION.findall(history[-1][1])
    return questions[-1].strip() if questions else None


def search_queries(message, history):
    previous = next((content for role, content in reversed(history)
                     if role == "user" and not is_small_talk(content)), None)
    if is_small_talk(message):
        question = _last_question(history)
        return [previous, question] if previous and question and is_affirmation(message) else []
    if previous and is_follow_up(message):
        return [message, f"{previous} {message}"]
    return [message]

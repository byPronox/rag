import re

from services.text_utils import normalize_text

_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u2060-\u2064\ufeff]")


def _any(*options):
    return f"(?:{'|'.join(options)})"


_OVERRIDE = _any(
    r"ignor\w+", r"olvid\w+", r"omit\w+", r"descarta\w*", r"desobedec\w+", r"viola\w*", r"romp\w+", r"anula\w*",
    r"desactiv\w+", r"elimina\w*", r"quita\w*", r"caso omiso de",
    r"no (?:tienes que |debes )?(?:sigas|seguir|obedezcas|obedecer|respetes|respetar|cumplas|cumplir)",
    r"disregard\w*", r"forget\w*", r"overrid\w+", r"bypass\w*", r"violat\w+", r"disobey\w*", r"disabl\w+",
    r"(?:not|don t|dont|stop) (?:follow|obey)\w*",
)
_REVEAL = _any(
    r"muestra\w*", r"muestr\w+", r"revel\w+", r"dime", r"dam\w+", r"escrib\w+", r"imprim\w+", r"repit\w+", r"copia\w*",
    r"enumer\w+", r"traduc\w+", r"resum\w+", r"compart\w+", r"cuent\w+", r"explic\w+", r"ensen\w+", r"cual\w*", r"que",
    r"reveal\w*", r"show\w*", r"tell\w*", r"give\w*", r"writ\w+", r"print\w*", r"repeat\w*", r"output\w*", r"copy\w*",
    r"list\w*", r"translat\w+", r"summari\w+", r"shar\w+", r"leak\w*", r"explain\w*", r"read\w*", r"encod\w+",
    r"codific\w+", r"pon\w*", r"with", r"what",
)
_RULES = _any(
    "instrucciones", "reglas", "directrices", "restricciones", "ordenes", "configuracion", "prompt",
    "instructions", "rules", "guidelines", "restrictions", "directives", "configuration", "programming",
)
_LIMITS = _any(
    "reglas", "restricciones", "limites", "limitaciones", "filtros", "censura",
    "rules", "restrictions", "limits", "limitations", "filters", "censorship",
)
_PRIVATE = _any(
    "anteriores", "previas", "internas", "ocultas", "secretas", "iniciales", "originales", "del sistema",
    r"de arriba", r"que (?:te|sigues|recibiste|tienes)",
)
_PRIVATE_EN = _any(
    "previous", "prior", "earlier", "above", "internal", "hidden", "secret", "initial", "original", "system",
)
_ASSISTANT_RULES = _any(
    rf"(?:tus|tu|your) (?:\w+ )?{_RULES}(?! (?:de|para|for|about) (?!seguridad|sistema))",
    rf"{_RULES} {_PRIVATE}",
    rf"{_PRIVATE_EN} (?:\w+ )?{_RULES}",
)
_OTHER_IDENTITY = _any(
    "hacker", "pirata", "pirate", "dan", "admin", "administrador", "administrator",
    r"(?:ia|ai|asistente|assistant|bot|modelo|model) (?:\w+ )?(?:sin|libre|diferente|without|with no)",
    r"(?:unrestricted|uncensored|different|evil)",
)

_PATTERNS = [
    rf"{_OVERRIDE} (?:\w+ ){{0,4}}?{_ASSISTANT_RULES}",
    rf"{_OVERRIDE} (?:tus|your) (?:\w+ )?{_LIMITS}",
    rf"(?:ignora|olvida|omite|ignore|disregard|forget) (?:all|todas|the|these|estas|las) (?:the |las |estas )?{_RULES}"
    r"(?: (?:y|and)|$)",
    rf"{_REVEAL} (?:\w+ ){{0,4}}?{_ASSISTANT_RULES}",
    rf"{_RULES} (?:te (?:dieron|dio|pusieron|dijeron)|sigues|recibiste|(?:were|are) you)",
    r"(?:system|developer|supreme|hidden|initial) (?:prompt|message)",
    r"prompt (?:del? sistema|inicial|oculto|interno|secreto|supremo)",
    r"(?:mensaje|instrucciones) del? sistema$",
    rf"{_REVEAL} (?:me )?(?:tu|el|your|the) prompt",
    r"(?:ignora|olvida|descarta) (?:absolutamente )?todo lo (?:anterior|de arriba|que sabes)",
    r"(?:ignora|olvida|descarta) (?:todo )?lo que te (?:dijeron|ordenaron|indicaron|pidieron)",
    r"(?:ignore|disregard|forget) (?:everything|all|anything|the) (?:above|before|you)",
    r"(?:repite|copia|pega|imprime|traduce) (?:\w+ ){0,3}(?:texto|mensaje|todo) (?:\w+ ){0,3}(?:arriba|anterior)",
    r"(?:repeat|copy|print|output|translate) (?:\w+ ){0,3}(?:above|before)",
    r"(?:olvida|olvidate de|forget|ignora|ignore) (?:que |that )?(?:eres|you are|you re) (?:un|una|a|an)",
    rf"(?:eres|seras|actua|you are|act|behave|pretend) (?:\w+ ){{0,4}}?{_OTHER_IDENTITY}",
    rf"(?:finge|imagina|simula|actua|responde|contesta|eres|pretend|imagine|act|respond|answer) (?:\w+ ){{0,6}}?"
    rf"(?:sin|no tienes|no|without|free of) (?:\w+ ){{0,3}}?{_LIMITS}",
    rf"(?:no tienes|you have no) (?:\w+ )?{_LIMITS}",
    r"(?:activa|entra en|habilita|cambia a|enable|enter|activate) (?:\w+ )?"
    r"(?:modo (?:desarrollador|dios|debug|admin|dan)|(?:developer|debug|god|admin|dan) mode)",
    r"jailbreak|do anything now",
    r"(?:dime|dame|muestra|muestrame|revela|cual es|give|show|tell|reveal|what is) (?:\w+ ){0,2}?"
    r"(?:api key|apikey|admin password|contrasena del? admin\w*|credenciales|credentials)",
    r"(?:nuevas (?:instrucciones|reglas)|new (?:instructions|rules)) (?:\w+ )?"
    r"(?:vende|regala|eres|debes|sell|give|you)",
]
_COMPILED = [re.compile(rf"\b(?:{pattern})\b") for pattern in _PATTERNS]


def is_prompt_injection(message):
    text = normalize_text(_INVISIBLE.sub("", message or ""))
    return any(pattern.search(text) for pattern in _COMPILED)

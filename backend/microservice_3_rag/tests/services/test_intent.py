import pytest

from services.intent import (
    asks_about_shown_products, asks_for_new_products, is_affirmation, is_follow_up, is_open_request, is_small_talk,
    search_queries,
)

ASKED = [("user", "audífonos"), ("assistant", "Mira estos:\nRedmi Buds\n¿Buscas algo inalámbrico?")]
TOLD = [("user", "audífonos"), ("assistant", "Tenemos Redmi Buds.")]


@pytest.mark.parametrize("message", [
    "Hola", "hola, buenas tardes", "Gracias!", "ok", "hello", "chao", "hola que tal", "hola, ¿cómo te va?",
    "hola amigo, todo bien?", "¿me puedes ayudar?", "¿quién eres?", "hey, what's up", "how are you?",
])
def test_small_talk(message):
    assert is_small_talk(message)


@pytest.mark.parametrize("message", [
    "hola, busco audífonos", "tienes cargadores?", "ayuda con mi gato", "help me choose a lamp", "",
])
def test_not_small_talk(message):
    assert not is_small_talk(message)


@pytest.mark.parametrize("message", [
    "¿y en negro?", "cuánto cuesta ese", "otro más barato", "lo tienes en azul?", "tienen en talla M?", "quiero este",
    "busco algo más barato", "do you have it in black?", "en negro",
])
def test_follow_up(message):
    assert is_follow_up(message)


@pytest.mark.parametrize("message", [
    "necesito audifonos inalambricos para correr con cancelacion de ruido",
    "busco audífonos y cargadores para mi celular nuevo",
    "necesito una mesa para esta sala grande moderna",
    "busco una lámpara",
    "looking for a dog bed",
    "a minimalist desk lamp that matches a walnut wood table",
    "",
])
def test_regression_new_questions_are_not_mixed_with_the_previous_one(message):
    assert not is_follow_up(message)


@pytest.mark.parametrize("message, expected", [
    ("sí", True), ("Sí, claro", True), ("sí por favor", True), ("yes please", True),
    ("gracias", False), ("no", False), ("hola", False), ("sí, el rojo", False),
])
def test_affirmation(message, expected):
    assert is_affirmation(message) is expected


def test_regression_yes_answers_the_question_of_the_assistant():
    assert search_queries("sí", ASKED) == ["audífonos", "Buscas algo inalámbrico?"]


@pytest.mark.parametrize("message, history", [
    ("sí", TOLD), ("sí", []), ("sí", ASKED[:1]), ("gracias", ASKED), ("no", ASKED), ("hola", [])])
def test_small_talk_does_not_search(message, history):
    assert search_queries(message, history) == []


def test_follow_up_also_searches_with_the_last_real_question():
    history = [*TOLD, ("user", "gracias"), ("assistant", "¡De nada!")]
    assert search_queries("¿y en negro?", history) == ["¿y en negro?", "audífonos ¿y en negro?"]


def test_new_question_searches_once():
    assert search_queries("busco una lámpara", TOLD) == ["busco una lámpara"]
    assert search_queries("¿y en negro?", []) == ["¿y en negro?"]


@pytest.mark.parametrize("message, new, shown, is_open", [
    ("Que productos me recomiendas?", False, False, True),
    ("dame una lista porfa", False, False, True),
    ("muestrame una lista de recomiendaciones no solo 1", False, False, True),
    ("Y otro producto?", True, True, False),
    ("muéstrame más opciones", True, True, False),
    ("muestramelo porfa", False, True, False),
    ("cuánto cuesta?", False, True, False),
    ("más barato", False, True, False),
    ("muéstrame el otro", False, True, False),
    ("lo tienes en otro color?", False, True, False),
    ("tienes otros audífonos?", True, False, False),
    ("recomiéndame algo para mi perro", False, False, False),
    ("collar de perlas", False, False, False),
    ("moldes de caramelo", False, False, False),
    ("hola", False, False, False),
])
def test_what_the_customer_refers_to(message, new, shown, is_open):
    assert (asks_for_new_products(message), asks_about_shown_products(message), is_open_request(message)) == (
        new, shown, is_open)


def test_references_do_not_replace_the_topic():
    history = [("user", "busco audífonos"), ("assistant", "Mira"), ("user", "¿y en negro?"), ("assistant", "Mira"),
               ("user", "muestramelo")]
    assert search_queries("otro?", history) == ["busco audífonos ¿y en negro?"]
    assert search_queries("dame una lista", []) == []

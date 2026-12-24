from unittest.mock import MagicMock, patch

import pytest

from services.chat_retrieval import retrieve_for_chat


def product(variant_id, name="Producto", score=0.5):
    return {"variant_id": variant_id, "template_id": variant_id, "name": name, "stock": 1.0, "score": score}


BOWLS, BOXES, DOGS, CATS, POST = (product(i, name) for i, name in enumerate(
    ["Tazones", "Contenedores", "Juguetes perro", "Juguetes gato", "Rascador"], start=1))
HISTORY = [("user", "¿Qué productos me recomiendas?"), ("assistant", "Te recomiendo los Tazones")]


@pytest.fixture(autouse=True)
def catalog():
    with patch("services.chat_retrieval.embedding_service.generate_vector", return_value=[0.1]), \
         patch("services.chat_retrieval.search_products", return_value=[]) as search, \
         patch("services.chat_retrieval.mentioned_products", return_value=[[BOWLS]]) as mentioned, \
         patch("services.chat_retrieval.quoted_products", return_value=[]) as quoted, \
         patch("services.chat_retrieval.suggested_products", return_value=[DOGS, CATS]) as suggested:
        yield {"search": search, "mentioned": mentioned, "quoted": quoted, "suggested": suggested}


def retrieve(message, history=(), reply_to=None):
    found = retrieve_for_chat(MagicMock(), 99, "7", message, list(history), reply_to)
    return [(item["variant_id"], item.get("origin")) for item in found]


def excluded(catalog):
    return sorted(catalog["suggested"].call_args.args[3])


@pytest.mark.parametrize("message", [
    "Que productos me recomiendas?", "muestrame una lista de recomiendaciones no solo 1", "dame una lista porfa",
    "qué venden?", "dame ideas", "what do you recommend?", "show me some products",
])
def test_regression_open_requests_always_get_products(catalog, message):
    assert retrieve(message) == [(3, "suggested"), (4, "suggested")]
    catalog["search"].assert_not_called()


@pytest.mark.parametrize("message", [
    "Y otro producto?", "Y otto producto aparte de ese?", "muéstrame más opciones", "otra cosa", "hay más?",
])
def test_regression_asking_for_another_product_never_repeats_the_shown_ones(catalog, message):
    catalog["mentioned"].return_value = [[BOXES], [BOWLS]]
    assert retrieve(message, HISTORY) == [(3, "suggested"), (4, "suggested")]
    assert excluded(catalog) == [1, 2]


def test_another_product_continues_the_previous_topic(catalog):
    catalog["search"].return_value = [BOWLS, BOXES]
    found = retrieve("otro?", [("user", "busco algo de cocina"), ("assistant", "Tazones")])
    assert catalog["search"].call_args.args[3] == "busco algo de cocina"
    assert found == [(2, None), (3, "suggested"), (4, "suggested")]
    assert catalog["suggested"].call_args.args[4] == 4 and excluded(catalog) == [1, 2]


def test_another_product_with_a_topic_only_searches_that_topic(catalog):
    catalog["search"].return_value = [BOWLS, POST]
    assert retrieve("tienes otros rascadores?", HISTORY) == [(5, None)]
    catalog["suggested"].assert_not_called()


def test_suggestions_start_again_when_everything_was_shown(catalog):
    catalog["suggested"].side_effect = [[], [BOWLS]]
    assert retrieve("otro?", HISTORY) == [(1, "suggested")]
    assert catalog["suggested"].call_args.args[3] == []


@pytest.mark.parametrize("message", [
    "muestramelo porfa", "cuánto cuesta?", "cuántas unidades hay?", "quiero verlo", "dame más detalles", "ese",
])
def test_regression_references_use_the_last_shown_product(catalog, message):
    catalog["mentioned"].return_value = [[BOXES], [BOWLS]]
    assert retrieve(message, HISTORY) == [(2, "shown")]
    catalog["search"].assert_not_called()


def test_follow_up_with_a_detail_keeps_the_shown_products(catalog):
    catalog["search"].return_value = [POST]
    assert retrieve("¿y en negro?", HISTORY) == [(5, None), (1, "shown")]


def test_new_question_does_not_bring_the_shown_products(catalog):
    catalog["search"].return_value = [POST]
    assert retrieve("busco un rascador para gatos", HISTORY) == [(5, None)]


def test_product_not_found_still_offers_alternatives(catalog):
    assert retrieve("busco un helicoptero") == [(3, "suggested"), (4, "suggested")]
    catalog["mentioned"].assert_not_called()


def test_accepting_an_offer(catalog):
    more = [("user", "hola"), ("assistant", "Tazones\n¿Quieres ver más opciones?")]
    assert retrieve("sí", more) == [(3, "suggested"), (4, "suggested")]
    catalog["search"].return_value = [POST]
    detail = [("user", "hola"), ("assistant", "Tazones\n¿Te muestro un rascador?")]
    assert retrieve("sí", detail) == [(1, "shown"), (5, None)]


def test_small_talk_brings_no_products(catalog):
    assert retrieve("gracias", HISTORY) == []
    catalog["suggested"].assert_not_called()


def test_replying_to_a_card_puts_that_product_first(catalog):
    red, blue = dict(BOWLS, name="Tazones (Rojo)"), dict(BOWLS, variant_id=11, name="Tazones (Azul)")
    catalog["quoted"].return_value = [red, blue]
    catalog["search"].return_value = [BOWLS, BOXES, DOGS, CATS, POST]
    assert retrieve("algo parecido?", HISTORY, reply_to=1) == [
        (1, "quoted"), (11, "variant"), (2, None), (3, None), (4, None)]
    assert catalog["search"].call_args.args[3] == "Tazones (Rojo) algo parecido?"


def test_replying_to_a_deleted_product_continues_normally(catalog):
    assert retrieve("muestramelo", HISTORY, reply_to=77) == [(1, "shown")]


def test_context_size_is_limited(catalog):
    catalog["mentioned"].return_value = [[product(i) for i in range(1, 6)]]
    catalog["search"].return_value = [product(i) for i in range(11, 16)]
    assert len(retrieve("cuánto cuestan?", [("user", "ollas"), ("assistant", "x")])) == 8

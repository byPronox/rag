from unittest.mock import MagicMock, patch

import pytest

from services.pgvector_service import (
    catalog_filters, chat_params, company_categories, fetch_candidates, mentioned_products, public_product,
    search_params, search_products, suggested_products,
)

ROW = (1, 50, "SKU1", "Audífonos Pro", "desc", 15.5, "COP", 10, "Tecnologia", "https://p/1", "img.jpg", "7",
       ["auriculares"], "img128.jpg", False, 0.61)


def run_fetch(query="audifonos", filters=None, rows=(ROW,)):
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = list(rows)
    result = fetch_candidates(db, 3, "7", query, [0.1, 0.2], filters)
    statement, params = db.execute.call_args.args
    return result, str(statement), params


def test_fetch_maps_rows():
    empty = (2, None, None, "B", None, None, None, None, None, None, None, "global", None, None, None, 0.4)
    result, sql, _ = run_fetch(rows=[ROW, empty])
    assert "image_128_url" in sql
    assert result[0]["name"] == "Audífonos Pro" and result[0]["keywords"] == ["auriculares"]
    assert result[0]["image_128_url"] == "img128.jpg"
    assert result[0]["price"] == 15.5 and result[0]["stock"] == 10.0 and result[0]["similarity"] == 0.61
    assert result[1]["price"] == 0.0 and result[1]["stock"] == 0.0 and result[1]["keywords"] == []


def test_regression_filters_by_embedding_model_and_includes_global():
    _, sql, params = run_fetch()
    assert "embedding_model = :embedding_model" in sql
    assert sql.count("user_id = :user_id AND company_id IN (:company_id, 'global')") == 2
    assert params["embedding_model"] == "paraphrase-multilingual-MiniLM-L12-v2"


def test_lexical_branch_uses_search_text_keywords_and_trigrams():
    _, sql, params = run_fetch("Busco Audífonos para mi gato")
    assert "search_keywords" in sql
    assert "search_text LIKE ANY" in sql and "word_similarity(q.token, search_text)" in sql
    assert params["patterns"] == ["%audifono%", "%gato%"]
    assert params["fuzzy_tokens"] == ["audifono", "gato"]
    assert params["fuzzy_threshold"] == 0.5


def test_regression_lexical_branch_keeps_the_best_matches():
    _, sql, params = run_fetch("audifonos bluetooth")
    lexical = sql.split("UNION")[1]
    assert "search_text LIKE w.pattern" in lexical
    assert "DESC, embedding <=> CAST(:vector AS vector) LIMIT :lexical_candidates" in lexical
    assert params["lexical_candidates"] > params["candidates"]


def test_short_tokens_skip_trigram_condition():
    _, sql, _ = run_fetch("gps")
    assert "LIKE ANY" in sql and "word_similarity" not in sql


def test_no_lexical_branch_without_tokens():
    _, sql, _ = run_fetch("para mi")
    assert "UNION" not in sql


def test_filters_are_bound_parameters():
    _, sql, params = run_fetch(filters={"category": "Tecnologia", "min_price": 10, "max_price": 99,
                                        "in_stock_only": True})
    assert "lower(category) = lower(:category)" in sql
    assert "price_included >= :min_price" in sql and "price_included <= :max_price" in sql
    assert "(stock > 0 OR allow_out_of_stock_order)" in sql
    assert params["category"] == "Tecnologia" and params["min_price"] == 10 and params["max_price"] == 99


@patch("services.pgvector_service.fetch_candidates")
def test_search_products_ranks_candidates(mock_fetch):
    mock_fetch.return_value = [
        {"variant_id": 1, "template_id": 1, "name": "Audífonos Pro", "category": "Tecnologia", "stock": 5,
         "similarity": 0.6, "keywords": []},
        {"variant_id": 2, "template_id": 2, "name": "Cama", "category": "Mascotas", "stock": 5,
         "similarity": 0.2, "keywords": []},
    ]
    result = search_products(MagicMock(), 3, "7", "audifonos", [0.1], search_params())
    assert [p["variant_id"] for p in result] == [1]


def test_params_come_from_settings():
    params = search_params()
    assert params.min_similarity == 0.35 and params.keyword_weight == 0.30 and params.name_weight == 0.30
    assert chat_params().limit == 5


def test_public_product_hides_internal_fields():
    data = public_product({"variant_id": 1, "name": "A ", "description": "x", "keywords": ["k"], "stock": 0,
                           "image_url": "big.jpg"})
    assert "description" not in data and "keywords" not in data
    assert data["in_stock"] is False and data["price"] == 0.0
    assert data["name"] == "A" and data["image_128_url"] == "big.jpg"


@pytest.mark.parametrize("stock, sells_without_stock, in_stock", [
    (3, False, True), (0, True, True), (-2, True, True), (None, True, True), (0, False, False), (-2, False, False)])
def test_regression_products_sold_without_stock_are_not_shown_as_sold_out(stock, sells_without_stock, in_stock):
    data = public_product({"variant_id": 1, "stock": stock, "allow_out_of_stock_order": sells_without_stock})
    assert (data["in_stock"], data["stock"]) == (in_stock, stock or 0)


def test_public_product_with_detail_description():
    data = public_product({"variant_id": 1, "name": "Blush", "image_128_url": "small.jpg",
                           "description": "*• Realza tu maquillaje.* Muy práctico.\n*ESPECIFICACIONES:* Peso 5g"},
                          with_description=True)
    assert data["description"] == "Realza tu maquillaje. Muy práctico"
    assert data["image_128_url"] == "small.jpg"


def test_company_categories():
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = [("Tecnologia",), ("Cocina",)]
    assert company_categories(db, 3, "7") == ["Tecnologia", "Cocina"]


def test_catalog_filters_returns_categories_and_main_currency_range():
    db = MagicMock()
    db.execute.return_value.fetchone.return_value = ("COP", 10, 90)
    db.execute.return_value.fetchall.return_value = [("Cocina",)]
    assert catalog_filters(db, 3, "7") == {"categories": ["Cocina"], "min_price": 10, "max_price": 90,
                                           "currency": "COP"}


def test_catalog_filters_of_an_empty_catalog():
    db = MagicMock()
    db.execute.return_value.fetchone.return_value = None
    db.execute.return_value.fetchall.return_value = []
    assert catalog_filters(db, 3, "7") == {"categories": [], "min_price": None, "max_price": None, "currency": None}


PRODUCT_ROW = ROW[:15]


def catalog_db(*rows):
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = [
        (variant_id, 1, "S", name, *PRODUCT_ROW[4:]) for variant_id, name in rows]
    return db


def test_mentioned_products_are_grouped_by_message_newest_first():
    db = catalog_db((1, "Camiseta azul grande"), (2, "Camiseta"), (3, " Gorra "))
    groups = mentioned_products(db, 5, "7", ["Gorra y luego Camiseta azul grande", "hola", "Camiseta, Gorra"])
    assert [[product["variant_id"] for product in group] for group in groups] == [[2, 3], [3, 1]]
    sql, params = str(db.execute.call_args.args[0]), db.execute.call_args.args[1]
    assert "user_id = :user_id AND company_id IN (:company_id, 'global')" in sql
    assert params["user_id"] == 5 and params["company_id"] == "7"


def test_suggestions_are_available_products_of_the_store():
    db = catalog_db((1, "Gorra"))
    assert suggested_products(db, 5, "7", [9], 3)[0]["name"] == "Gorra"
    sql, params = str(db.execute.call_args.args[0]), db.execute.call_args.args[1]
    assert "user_id = :user_id AND company_id IN (:company_id, 'global')" in sql
    assert "(stock > 0 OR allow_out_of_stock_order)" in sql
    assert params == {"user_id": 5, "company_id": "7", "excluded": [9], "limit": 3}

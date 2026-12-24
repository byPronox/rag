from unittest.mock import patch

import pytest
from fastapi import HTTPException

RESULT = {"variant_id": 1, "template_id": 1, "sku": "S1", "name": "Teclado Mecánico", "price": 100.0,
          "currency": "USD", "stock": 3.0, "category": "Tecnologia", "image_url": None, "url": None,
          "score": 0.71, "similarity": 0.61, "description": "interna", "keywords": ["secreta"]}


@pytest.fixture(autouse=True)
def setup(mock_db_session):
    with patch("api.routes.search.get_active_company") as company, \
         patch("api.routes.search.embedding_service.generate_vector", return_value=[0.5, 0.5]), \
         patch("api.routes.search.search_products", return_value=[RESULT]) as search, \
         patch("api.routes.search.SessionLocal") as session:
        session.return_value.__enter__.return_value = mock_db_session
        yield {"company": company, "search": search}


def post(client, **payload):
    body = {"query": "teclado rgb", "company_id": "123", "session_id": "sess-1", **payload}
    return client.post("/api/v1/search/", json=body)


def test_search_success_keeps_widget_contract(test_client, mock_db_session):
    response = post(test_client)
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1 and data["query"] == "teclado rgb"
    item = data["results"][0]
    assert item["name"] == "Teclado Mecánico" and item["price"] == 100.0 and "image_url" in item
    assert "description" not in item and "keywords" not in item
    mock_db_session.commit.assert_called_once()


def test_search_passes_filters_and_caps_limit(test_client, setup):
    post(test_client, limit=500, category="Tecnologia", min_price=1, max_price=9, in_stock_only=True)
    args, kwargs = setup["search"].call_args
    assert args[5].limit == 20
    assert kwargs["filters"] == {"category": "Tecnologia", "min_price": 1.0, "max_price": 9.0, "in_stock_only": True}


def test_history_saves_the_metrics(test_client, mock_db_session):
    post(test_client, query="  teclado rgb ")
    params = mock_db_session.execute.call_args.args[1]
    assert params["count"] == 1 and params["top"] == 0.61 and params["lat"] >= 0
    assert params["q"] == "teclado rgb" and params["uid"] == 99 and params["cid"] == "123"


def test_history_failure_does_not_break_search(test_client, mock_db_session):
    mock_db_session.execute.side_effect = Exception("db down")
    response = post(test_client)
    assert response.status_code == 200
    mock_db_session.rollback.assert_called_once()


def test_regression_blank_query_is_not_saved_as_a_failed_search(test_client, mock_db_session, setup):
    response = post(test_client, query="   ")
    assert response.json() == {"query": "", "count": 0, "results": []}
    setup["search"].assert_not_called()
    mock_db_session.execute.assert_not_called()


def test_regression_empty_filters_do_not_count_as_a_failed_search(test_client, mock_db_session, setup):
    setup["search"].return_value = []
    assert post(test_client, category="Cocina").json()["count"] == 0
    mock_db_session.execute.assert_not_called()

    post(test_client)
    assert mock_db_session.execute.call_args.args[1]["count"] == 0


def test_inactive_company_returns_404(test_client, setup):
    setup["company"].side_effect = HTTPException(status_code=404, detail="Company configuration not found")
    assert post(test_client).status_code == 404


def test_invalid_payload(test_client):
    assert post(test_client, query="").status_code == 422
    assert post(test_client, min_price=-1).status_code == 422
    assert post(test_client, min_price=50, max_price=10).status_code == 422


def test_filters_for_the_widget(test_client, setup):
    filters = {"categories": ["Cocina"], "min_price": 5.0, "max_price": 90.0, "currency": "USD"}
    with patch("api.routes.search.catalog_filters", return_value=filters) as catalog:
        response = test_client.get("/api/v1/search/filters?company_id=123")
    assert response.json() == filters
    assert catalog.call_args.args[1:] == (99, "123")


def test_filters_of_an_inactive_company(test_client, setup):
    setup["company"].side_effect = HTTPException(status_code=404, detail="Company configuration not found")
    assert test_client.get("/api/v1/search/filters?company_id=9").status_code == 404

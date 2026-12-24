from unittest.mock import patch

import pytest
from sqlalchemy import text

KEY_A, KEY_B = {"X-API-Key": "key-a"}, {"X-API-Key": "key-b"}

SEED = """
INSERT INTO users VALUES (1, true), (2, true), (3, false);
INSERT INTO user_configs VALUES (1, 'key-a', true), (2, 'key-b', true), (3, 'key-c', true);
INSERT INTO global_settings VALUES (1, 'groq', false, 'SUPREME RULES');
INSERT INTO user_companies VALUES
    (1, '10', 'Tienda A', 'PROMPT DE A', 'm', 'Hola A', '#aaaaaa', 'Bot', true),
    (2, '10', 'Tienda B', 'PROMPT DE B', 'm', 'Hola B', '#bbbbbb', 'Bot', true),
    (1, '11', 'Solo A', 'PROMPT DE A', 'm', 'Hola A', '#aaaaaa', 'Bot', true),
    (1, '12', 'Inactiva A', 'PROMPT DE A', 'm', 'Hola A', '#aaaaaa', 'Bot', false);
INSERT INTO product_embeddings VALUES
    (1, 1, '10', 'Cocina', 5, 20, 'USD'), (2, 1, 'global', 'Hogar', 5, 80, 'USD'), (3, 1, '11', 'Oficina', 5, 1, 'USD'),
    (4, 2, '10', 'Mascotas', 5, 900, 'COP'), (5, 2, 'global', 'Belleza', 5, 700, 'COP');
INSERT INTO chat_history (session_id, user_id, company_id, role, message) VALUES
    ('s1', 1, '10', 'user', 'mensaje privado de A'), ('s1', 1, '11', 'user', 'mensaje de la otra compañía');
"""

PRODUCTS = [
    {"variant_id": 1, "user_id": 1, "company_id": "10", "name": "Olla de A", "stock": 5.0, "similarity": 0.9},
    {"variant_id": 4, "user_id": 2, "company_id": "10", "name": "Olla de B", "stock": 5.0, "similarity": 0.9},
]


def fake_candidates(_db, user_id, company_id, *_):
    return [product for product in PRODUCTS if (product["user_id"], product["company_id"]) == (user_id, company_id)]


@pytest.fixture(autouse=True)
def seed(sqlite_sessions):
    with sqlite_sessions() as db:
        for statement in filter(str.strip, SEED.split(";")):
            db.execute(text(statement))
        db.commit()
    with patch("api.routes.search.SessionLocal", sqlite_sessions), \
         patch("api.routes.search.embedding_service.generate_vector", return_value=[0.1]), \
         patch("services.pgvector_service.fetch_candidates", side_effect=fake_candidates), \
         patch("api.routes.chat.generate_rag_response", return_value=("Mira [P1]", 10)) as llm:
        yield llm


def chat(client, key, company_id="10"):
    return client.post("/api/v1/chat/", headers=key,
                       json={"session_id": "s1", "message": "busco ollas", "company_id": company_id})


def search(client, key, company_id="10"):
    return client.post("/api/v1/search/", headers=key, json={"query": "ollas", "company_id": company_id})


def all_endpoints(client, key, company_id):
    return [
        search(client, key, company_id),
        client.get(f"/api/v1/search/filters?company_id={company_id}", headers=key),
        chat(client, key, company_id),
        client.get(f"/api/v1/chat/config?company_id={company_id}", headers=key),
    ]


def test_company_of_another_tenant_is_not_found(real_client):
    assert [response.status_code for response in all_endpoints(real_client, KEY_B, "11")] == [404] * 4


def test_inactive_company_is_not_found(real_client):
    assert [response.status_code for response in all_endpoints(real_client, KEY_A, "12")] == [404] * 4


@pytest.mark.parametrize("key", ["", "unknown", "key-c", "key-a' OR '1'='1"])
def test_invalid_keys_and_disabled_accounts_are_rejected(real_client, key):
    responses = all_endpoints(real_client, {"X-API-Key": key}, "10")
    assert [response.status_code for response in responses] == [401] * 4


def test_same_company_id_returns_only_own_products(real_client):
    names = [[product["name"] for product in search(real_client, key).json()["results"]] for key in (KEY_A, KEY_B)]
    assert names == [["Olla de A"], ["Olla de B"]]


def test_filters_only_describe_the_own_catalog(real_client):
    own = real_client.get("/api/v1/search/filters?company_id=10", headers=KEY_A).json()
    assert own == {"categories": ["Cocina", "Hogar"], "min_price": 20.0, "max_price": 80.0, "currency": "USD"}


def test_config_shows_the_own_company_without_its_prompt(real_client):
    response = real_client.get("/api/v1/chat/config?company_id=10", headers=KEY_B)
    assert response.json()["company_name"] == "Tienda B"
    assert "PROMPT" not in response.text


def test_same_session_id_never_mixes_conversations(real_client, seed):
    chat(real_client, KEY_B)
    context = seed.call_args.kwargs
    assert context["chat_history"] == [] and context["tenant_prompt"] == "PROMPT DE B"
    assert [product["name"] for product in context["context_products"]] == ["Olla de B"]
    assert context["categories"] == ["Belleza", "Mascotas"]

    chat(real_client, KEY_A)
    assert seed.call_args.kwargs["chat_history"] == [("user", "mensaje privado de A")]


def test_history_is_saved_under_the_owner(real_client, sqlite_sessions):
    search(real_client, KEY_B)
    chat(real_client, KEY_B)
    with sqlite_sessions() as db:
        assert db.execute(text("SELECT user_id, query_text, results_count FROM search_history")).fetchall() == [
            (2, "ollas", 1)]
        saved = db.execute(text("SELECT role, message FROM chat_history WHERE user_id = 2 ORDER BY id")).fetchall()
        assert saved == [("user", "busco ollas"), ("assistant", "Mira")]


def test_disabling_an_account_blocks_its_widgets_at_once(real_client, sqlite_sessions):
    assert search(real_client, KEY_A).status_code == 200
    with sqlite_sessions() as db:
        db.execute(text("UPDATE users SET is_active = false WHERE id = 1"))
        db.commit()
    assert search(real_client, KEY_A).status_code == 401


def test_maintenance_mode_blocks_every_endpoint(real_client, sqlite_sessions):
    with sqlite_sessions() as db:
        db.execute(text("UPDATE global_settings SET maintenance_mode = true"))
        db.commit()
    assert [response.status_code for response in all_endpoints(real_client, KEY_A, "10")] == [503] * 4

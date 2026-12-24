from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import validate_tenant_api_key
from database.connection import get_db
from main import app

SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY, is_active BOOLEAN);
CREATE TABLE user_configs (user_id INTEGER, system_api_key TEXT, is_active BOOLEAN);
CREATE TABLE global_settings (id INTEGER, groq_api_key TEXT, maintenance_mode BOOLEAN, supreme_system_prompt TEXT);
CREATE TABLE user_companies (user_id INTEGER, platform_company_id TEXT, company_name TEXT, system_prompt TEXT,
    selected_llm_model TEXT, welcome_message TEXT, theme_color TEXT, chat_icon TEXT, is_active BOOLEAN);
CREATE TABLE product_embeddings (variant_id INTEGER, user_id INTEGER, company_id TEXT, category TEXT, stock REAL,
    price_included REAL, currency TEXT, display_name TEXT, template_id INTEGER, sku TEXT, description TEXT,
    website_url TEXT, image_512_url TEXT, search_keywords TEXT, image_128_url TEXT,
    allow_out_of_stock_order BOOLEAN DEFAULT false);
CREATE TABLE chat_history (id INTEGER PRIMARY KEY, session_id TEXT, user_id INTEGER, company_id TEXT, role TEXT,
    message TEXT, tokens_used INTEGER, latency_ms INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE search_history (id INTEGER PRIMARY KEY, user_id INTEGER, company_id TEXT, session_id TEXT,
    query_text TEXT, results_count INTEGER, top_score REAL, latency_ms INTEGER);
CREATE TABLE product_clicks (id INTEGER PRIMARY KEY, user_id INTEGER, company_id TEXT, session_id TEXT,
    variant_id INTEGER, product_name TEXT, source TEXT);
"""


@pytest.fixture
def mock_db_session():
    return MagicMock()


@pytest.fixture
def test_client(mock_db_session):
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[validate_tenant_api_key] = lambda: {
        "user_id": 99, "groq_api_key": "key", "supreme_prompt": "Supreme"}
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def sqlite_sessions():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.begin() as connection:
        connection.connection.create_function("strpos", 2, lambda content, name: content.find(name) + 1)
        for statement in filter(str.strip, SCHEMA.split(";")):
            connection.execute(text(statement))
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def real_client(sqlite_sessions):
    def sqlite_db():
        with sqlite_sessions() as db:
            yield db

    app.dependency_overrides[get_db] = sqlite_db
    yield TestClient(app)
    app.dependency_overrides.clear()

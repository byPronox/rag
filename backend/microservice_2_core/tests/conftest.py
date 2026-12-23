import math

import pytest
from unittest.mock import MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main
from api.routes.admin_routes import router as admin_router
from api.routes.api_keys import router as api_keys_router
from api.routes.auth_routes import router as auth_router
from api.routes.user_routes import router as user_router
from config.settings import settings
from database.connection import get_db
from models.schema import AIModel, Base, GlobalSetting, Platform, User, UserCompany, UserConfig
from security.jwt_handler import get_password_hash


@pytest.fixture
def mock_db_session():
    session = MagicMock()
    return session


@pytest.fixture
def test_client():
    app = FastAPI()
    app.include_router(auth_router, prefix="/auth")
    app.include_router(admin_router, prefix="/admin")
    app.include_router(user_router, prefix="/user")
    app.include_router(api_keys_router, prefix="/api-keys")
    return TestClient(app)


@pytest.fixture
def mock_admin_user():
    user = MagicMock()
    user.id = 1
    user.email = "admin@rag.com"
    user.role = "admin"
    user.is_active = True
    user.hashed_password = "hashed_pass"
    user.token_version = 1
    return user


@pytest.fixture
def mock_tenant_user():
    user = MagicMock()
    user.id = 99
    user.email = "tenant@company.com"
    user.role = "user"
    user.is_active = True
    user.hashed_password = "hashed_pass"
    user.token_version = 1
    return user


PASSWORD = "Password123"
PASSWORD_HASH = get_password_hash(PASSWORD)
FRONTEND_ORIGIN = "https://panel.example.com"


def _add_postgres_functions(connection, _):
    connection.create_function("floor", 1, math.floor)
    connection.create_function(
        "translate", 3, lambda text, source, target: text and text.translate(str.maketrans(source, target)))


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    event.listen(engine, "connect", _add_postgres_functions)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    session.add_all([
        Platform(id="odoo", name="Odoo", is_active=True),
        Platform(id="woocommerce", name="WooCommerce", is_active=False),
        GlobalSetting(id=1),
        AIModel(id="openai/gpt-oss-20b", name="GPT-OSS 20B", is_active=True),
        AIModel(id="disabled-llm", name="Disabled"),
        AIModel(id="minilm", name="MiniLM", type="embedding", is_active=True),
        User(id=1, email="admin@rag.com", hashed_password=PASSWORD_HASH, role="admin"),
        User(id=2, email="tenant@shop.com", hashed_password=PASSWORD_HASH, role="user"),
        UserConfig(user_id=2, system_api_key="rag_tenant"),
        UserCompany(user_id=2, platform_company_id="1", company_name="Shop EC", selected_llm_model="openai/gpt-oss-20b"),
        UserCompany(user_id=2, platform_company_id="2", company_name="Shop CO", selected_llm_model="openai/gpt-oss-20b"),
    ])
    session.commit()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def new_client(db, monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_URLS", [FRONTEND_ORIGIN])
    main.app.dependency_overrides[get_db] = lambda: db
    yield lambda: TestClient(main.app, base_url="https://testserver")
    main.app.dependency_overrides.clear()


@pytest.fixture
def sign_in(new_client):
    def _sign_in(email, password=PASSWORD):
        client = new_client()
        response = client.post("/api/v1/auth/login", data={"username": email, "password": password})
        assert response.status_code == 200, response.text
        return client
    return _sign_in


@pytest.fixture
def admin(sign_in):
    return sign_in("admin@rag.com")


@pytest.fixture
def tenant(sign_in):
    return sign_in("tenant@shop.com")

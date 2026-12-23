from unittest.mock import patch, MagicMock

import pytest
import requests

from database.connection import get_db
from api.deps import get_current_admin
from models.schema import GlobalSetting


def test_get_all_models(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    model_mock = MagicMock()
    model_mock.id = "llama3-8b-8192"
    model_mock.name = "LLAMA3-8B"
    model_mock.provider = "Groq"
    model_mock.type = "llm"
    model_mock.is_active = True
    model_mock.description = "Test description"
    model_mock.context_window = 8192
    model_mock.dimensions = None

    mock_db_session.query.return_value.all.return_value = [model_mock]

    response = test_client.get("/admin/models")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == "llama3-8b-8192"


def test_update_model_status_success(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    model_mock = MagicMock()
    model_mock.id = "llama3-8b-8192"
    model_mock.name = "LLAMA3-8B"
    model_mock.provider = "Groq"
    model_mock.type = "llm"
    model_mock.description = "Official model"
    model_mock.context_window = 8192
    model_mock.dimensions = None
    model_mock.is_active = False

    mock_db_session.query.return_value.filter.return_value.first.return_value = model_mock

    response = test_client.put("/admin/models/llama3-8b-8192", json={"is_active": True})

    assert response.status_code == 200
    assert model_mock.is_active is True
    mock_db_session.commit.assert_called_once()


def test_update_model_status_not_found(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    mock_db_session.query.return_value.filter.return_value.first.return_value = None

    response = test_client.put("/admin/models/fake-model-id", json={"is_active": True})

    assert response.status_code == 404


@patch('api.routes.admin_routes.requests.get')
def test_sync_models_with_groq_success(mock_get, test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    settings_mock = MagicMock()
    settings_mock.groq_api_key = "master_key_123"

    mock_db_session.query.return_value.filter.return_value.first.side_effect = [settings_mock, None]

    mock_response = MagicMock()
    mock_response.json.return_value = {"data": [{"id": "llama3-8b-8192", "context_window": 8192}]}
    mock_get.return_value = mock_response

    response = test_client.post("/admin/models/sync")
    assert response.status_code == 200
    assert "new models were added" in response.json()["message"].lower()


def test_sync_models_missing_api_key(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    settings_mock = MagicMock()
    settings_mock.groq_api_key = None
    mock_db_session.query.return_value.filter.return_value.first.return_value = settings_mock

    response = test_client.post("/admin/models/sync")

    assert response.status_code == 400
    assert "not configured" in response.json()["detail"].lower()


MODELS = "/api/v1/admin/models"


@pytest.fixture
def groq(db):
    db.get(GlobalSetting, 1).groq_api_key = "gsk_secret"
    db.commit()
    with patch("api.routes.admin_routes.requests.get") as get:
        yield get


def test_sync_only_adds_new_chat_models(admin, groq):
    names = ["openai/gpt-oss-20b", "qwen/qwen3", "whisper-large", "canopylabs/orpheus-v1", "meta/prompt-guard-2",
             "openai/gpt-oss-safeguard-20b", "groq/compound", "allam-2-7b"]
    groq.return_value.json.return_value = {"data": [{"id": name} for name in names]}

    assert "1 new" in admin.post(f"{MODELS}/sync").json()["message"]
    assert {model["id"]: model["is_active"] for model in admin.get(MODELS).json()} == {
        "openai/gpt-oss-20b": True, "disabled-llm": False, "minilm": True, "qwen/qwen3": False}


def test_sync_reports_connection_errors_without_internal_details(admin, groq):
    groq.side_effect = requests.ConnectionError("host interno 10.0.0.1")

    response = admin.post(f"{MODELS}/sync")

    assert response.status_code == 502
    assert response.json()["detail"] == "Could not connect to Groq. Please try again later."


def test_sync_reports_a_rejected_key(admin, groq):
    groq.return_value.status_code = 401

    response = admin.post(f"{MODELS}/sync")

    assert response.status_code == 502
    assert "rejected the API key" in response.json()["detail"]


def test_default_model_cannot_be_disabled(admin):
    response = admin.put(f"{MODELS}/openai/gpt-oss-20b", json={"is_active": False})

    assert response.status_code == 400
    assert "default" in response.json()["detail"]

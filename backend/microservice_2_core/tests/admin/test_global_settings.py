from unittest.mock import MagicMock
from database.connection import get_db
from api.deps import get_current_admin
from models.schema import GlobalSetting


def test_get_global_settings(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    settings_mock = GlobalSetting(
        id=1,
        default_llm_model="llama-3",
        default_embedding_model="all-MiniLM-L6-v2",
        default_welcome_message="Welcome",
        default_system_prompt="System",
        supreme_system_prompt="Supreme",
        maintenance_mode=False
    )
    mock_db_session.query.return_value.filter.return_value.first.return_value = settings_mock

    response = test_client.get("/admin/settings")

    assert response.status_code == 200
    assert response.json()["default_llm_model"] == "llama-3"


def test_update_global_settings(test_client, mock_db_session, mock_admin_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_admin] = lambda: mock_admin_user

    mock_settings = MagicMock()
    mock_db_session.query.return_value.filter.return_value.first.return_value = mock_settings

    payload = {
        "default_llm_model": "llama-3-new",
        "default_embedding_model": "all-MiniLM-new",
        "default_welcome_message": "New welcome message",
        "default_system_prompt": "New system prompt",
        "supreme_system_prompt": "New supreme prompt",
        "groq_api_key": "gsk_new_key_123",
        "maintenance_mode": True
    }

    response = test_client.put("/admin/settings", json=payload)

    assert response.status_code == 200
    assert "updated" in response.json()["message"].lower()
    assert mock_settings.default_llm_model == "llama-3-new"
    assert mock_settings.groq_api_key == "gsk_new_key_123"
    mock_db_session.commit.assert_called_once()

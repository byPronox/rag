from unittest.mock import MagicMock, patch
from database.connection import get_db
from api.deps import get_current_user


def test_update_user_password_success(test_client, mock_db_session, mock_tenant_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_user] = lambda: mock_tenant_user

    payload = {
        "current_password": "old_password",
        "new_password": "new_password_123"
    }

    with patch('api.routes.user_routes.verify_password', return_value=True), \
         patch('database.accounts.get_password_hash', return_value="new_hash"):

        response = test_client.put("/user/settings/password", json=payload)

        assert response.status_code == 200
        assert mock_tenant_user.hashed_password == "new_hash"
        mock_db_session.commit.assert_called_once()


def test_update_user_password_wrong_current(test_client, mock_db_session, mock_tenant_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_user] = lambda: mock_tenant_user

    payload = {
        "current_password": "wrong_password",
        "new_password": "new_password_123"
    }

    with patch('api.routes.user_routes.verify_password', return_value=False):
        response = test_client.put("/user/settings/password", json=payload)

        assert response.status_code == 400
        assert "incorrect" in response.json()["detail"].lower()


def test_logout_all_devices(test_client, mock_db_session, mock_tenant_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_user] = lambda: mock_tenant_user

    initial_version = mock_tenant_user.token_version

    response = test_client.post("/user/settings/logout-all")

    assert response.status_code == 200
    assert mock_tenant_user.token_version == initial_version + 1
    mock_db_session.commit.assert_called_once()


def test_regenerate_user_api_key_success(test_client, mock_db_session, mock_tenant_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_user] = lambda: mock_tenant_user

    config_mock = MagicMock()
    config_mock.system_api_key = "old_key"
    mock_db_session.query.return_value.filter.return_value.first.return_value = config_mock

    response = test_client.post("/user/settings/api-key/regenerate")

    assert response.status_code == 200
    assert "api_key" in response.json()
    assert config_mock.system_api_key != "old_key"
    mock_db_session.commit.assert_called_once()


def test_regenerate_user_api_key_not_found(test_client, mock_db_session, mock_tenant_user):
    test_client.app.dependency_overrides[get_db] = lambda: mock_db_session
    test_client.app.dependency_overrides[get_current_user] = lambda: mock_tenant_user

    mock_db_session.query.return_value.filter.return_value.first.return_value = None

    response = test_client.post("/user/settings/api-key/regenerate")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_new_password_must_be_different(tenant):
    response = tenant.put("/api/v1/user/settings/password", json={
        "current_password": "Password123", "new_password": "Password123"})

    assert response.status_code == 400
    assert "different" in response.json()["detail"]

from unittest.mock import patch

import pytest
from jose import jwt

from config.settings import settings
from models.schema import User

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
PASSWORD_URL = "/api/v1/user/settings/password"
FRONTEND_ORIGIN = "https://panel.example.com"


def test_email_is_not_case_sensitive_on_login(sign_in):
    assert sign_in(" Tenant@SHOP.com ").get(ME).json()["email"] == "tenant@shop.com"


def test_unknown_email_takes_the_same_path_as_a_wrong_password(new_client):
    with patch("security.jwt_handler.pwd_context.dummy_verify", return_value=False) as dummy_verify:
        unknown = new_client().post(LOGIN, data={"username": "ghost@shop.com", "password": "Password123"})
    wrong = new_client().post(LOGIN, data={"username": "tenant@shop.com", "password": "wrong"})

    dummy_verify.assert_called_once()
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_session_of_an_inactive_account_is_rejected(tenant, db):
    db.query(User).filter(User.id == 2).update({"is_active": False})
    db.commit()

    assert tenant.get(ME).status_code == 401


def test_token_without_version_is_rejected(new_client):
    token = jwt.encode({"sub": "tenant@shop.com"}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    assert new_client().get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_password_change_closes_other_sessions_and_keeps_the_current_one(tenant, sign_in):
    other_device = sign_in("tenant@shop.com")

    response = tenant.put(
        PASSWORD_URL, json={"current_password": "Password123", "new_password": "NewPassword1"})

    assert response.status_code == 200
    assert tenant.get(ME).status_code == 200
    assert other_device.get(ME).status_code == 401


def test_password_change_rejects_short_passwords(tenant):
    response = tenant.put(PASSWORD_URL, json={"current_password": "Password123", "new_password": "1"})

    assert response.status_code == 422


@pytest.mark.parametrize("origin", ["https://evil.example.com", "null", f"{FRONTEND_ORIGIN}.evil.com"])
def test_changes_from_other_sites_are_rejected(tenant, origin):
    response = tenant.post("/api/v1/user/settings/api-key/regenerate", headers={"Origin": origin})

    assert response.status_code == 403
    assert response.json()["detail"] == "Request origin not allowed."


def test_login_from_other_sites_is_rejected(new_client):
    response = new_client().post(
        LOGIN, data={"username": "tenant@shop.com", "password": "Password123"},
        headers={"Origin": "https://evil.example.com"})

    assert response.status_code == 403


@pytest.mark.parametrize("headers", [{"Origin": FRONTEND_ORIGIN}, {}])
def test_changes_from_the_panel_or_without_origin_are_allowed(tenant, headers):
    assert tenant.post("/api/v1/user/settings/api-key/regenerate", headers=headers).status_code == 200

import pytest

from models.schema import User, UserCompany, UserConfig

USERS = "/api/v1/admin/users"
ME = "/api/v1/auth/me"
LOGIN = "/api/v1/auth/login"
NEW_USER = {"email": "new@shop.com", "password": "Password123", "role": "user"}


def _user(db, email):
    return db.query(User).filter(User.email == email).one()


def test_list_users_shows_platform_and_llm_model(admin):
    admin_row, tenant_row = admin.get(USERS).json()

    assert tenant_row == {
        "id": 2, "email": "tenant@shop.com", "role": "user", "is_active": True,
        "platform": "Odoo", "llm_models": ["GPT-OSS 20B"], "connected_companies": 2,
    }
    assert admin_row["platform"] is None
    assert admin_row["llm_models"] == []


def test_list_users_keeps_the_id_of_a_model_missing_from_the_catalog(admin, db):
    db.query(UserCompany).filter(UserCompany.platform_company_id == "2").update({"selected_llm_model": "old-model"})
    db.commit()

    assert admin.get(USERS).json()[1]["llm_models"] == ["GPT-OSS 20B", "old-model"]


def test_created_user_gets_default_platform_and_can_sign_in(admin, sign_in, db):
    assert admin.post(USERS, json=NEW_USER).status_code == 200

    config = db.query(UserConfig).filter(UserConfig.user_id == _user(db, "new@shop.com").id).one()
    assert config.platform == "odoo"
    assert sign_in("new@shop.com").get(ME).json()["api_key"].startswith("rag_")


def test_created_user_gets_the_chosen_platform(admin, db):
    admin.put("/api/v1/admin/platforms/woocommerce", json={"is_active": True})

    assert admin.post(USERS, json={**NEW_USER, "platform": "woocommerce"}).status_code == 200
    assert _user(db, "new@shop.com").config.platform == "woocommerce"


@pytest.mark.parametrize("platform", ["woocommerce", "unknown"])
def test_user_cannot_be_created_on_an_unavailable_platform(admin, platform):
    response = admin.post(USERS, json={**NEW_USER, "platform": platform})

    assert response.status_code == 400
    assert response.json()["detail"] == "The selected platform is not available."


@pytest.mark.parametrize("change", [
    {"email": "not-an-email"}, {"password": "1234567"}, {"password": "x" * 73}, {"role": "superuser"},
])
def test_invalid_account_data_is_rejected(admin, change):
    assert admin.post(USERS, json={**NEW_USER, **change}).status_code == 422


def test_duplicated_email_is_rejected_ignoring_case(admin):
    response = admin.post(USERS, json={**NEW_USER, "email": "TENANT@shop.com"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Email is already in use."


def test_deactivated_user_loses_live_sessions_and_access(admin, tenant, new_client, db):
    assert admin.delete(f"{USERS}/2").status_code == 200

    assert tenant.get(ME).status_code == 401
    assert tenant.post("/api/v1/user/settings/api-key/regenerate").status_code == 401
    login = new_client().post(LOGIN, data={"username": "tenant@shop.com", "password": "Password123"})
    assert login.status_code == 403
    assert db.query(UserConfig).one().is_active is False
    assert not any(company.is_active for company in db.query(UserCompany))


def test_reactivated_user_recovers_access_but_not_old_sessions(admin, tenant, sign_in, db):
    admin.delete(f"{USERS}/2")

    assert admin.post(f"{USERS}/2/reactivate").status_code == 200

    assert tenant.get(ME).status_code == 401
    assert len(sign_in("tenant@shop.com").get("/api/v1/user/companies").json()) == 2
    assert db.query(UserConfig).one().is_active is True


def test_reactivating_an_active_user_keeps_the_session(admin, tenant):
    assert admin.post(f"{USERS}/2/reactivate").status_code == 200
    assert tenant.get(ME).status_code == 200


def test_admin_cannot_deactivate_own_account(admin):
    assert admin.delete(f"{USERS}/1").status_code == 400
    assert admin.get(ME).status_code == 200


def test_admin_assigns_a_new_password(admin, tenant, sign_in, new_client):
    response = admin.put(f"{USERS}/2/password", json={"new_password": "NewPassword1"})

    assert response.status_code == 200
    assert tenant.get(ME).status_code == 401
    old_login = new_client().post(LOGIN, data={"username": "tenant@shop.com", "password": "Password123"})
    assert old_login.status_code == 401
    assert sign_in("tenant@shop.com", "NewPassword1").get(ME).status_code == 200


def test_admin_keeps_session_when_changing_own_password(admin, sign_in):
    other_device = sign_in("admin@rag.com")

    assert admin.put(f"{USERS}/1/password", json={"new_password": "NewPassword1"}).status_code == 200

    assert admin.get(ME).status_code == 200
    assert other_device.get(ME).status_code == 401


def test_short_password_reset_is_rejected(admin):
    assert admin.put(f"{USERS}/2/password", json={"new_password": "short"}).status_code == 422


def test_admin_regenerates_api_key(admin, db):
    new_key = admin.post(f"{USERS}/2/api-key").json()["api_key"]

    assert new_key.startswith("rag_")
    assert db.query(UserConfig).one().system_api_key == new_key


@pytest.mark.parametrize("method, path, body", [
    ("DELETE", "/999", None),
    ("POST", "/999/reactivate", None),
    ("POST", "/999/api-key", None),
    ("PUT", "/999/password", {"new_password": "NewPassword1"}),
])
def test_unknown_user_returns_404(admin, method, path, body):
    assert admin.request(method, USERS + path, json=body).status_code == 404

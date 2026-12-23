REGISTER = "/api/v1/auth/register"
NEW_USER = {"email": "new@shop.com", "password": "Password123"}


def test_register_requires_an_administrator(new_client, tenant):
    assert new_client().post(REGISTER, json=NEW_USER).status_code == 401
    assert tenant.post(REGISTER, json=NEW_USER).status_code == 403


def test_register_creates_a_tenant_by_default(admin, sign_in):
    assert admin.post(REGISTER, json=NEW_USER).status_code == 200
    assert sign_in("new@shop.com").get("/api/v1/auth/me").json()["role"] == "user"


def test_register_rejects_an_existing_email(admin):
    response = admin.post(REGISTER, json={**NEW_USER, "email": "tenant@shop.com"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Email is already in use."

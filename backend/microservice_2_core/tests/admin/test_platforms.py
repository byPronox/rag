import pytest

PLATFORMS = "/api/v1/admin/platforms"


def _state(admin):
    return {row["id"]: (row["is_active"], row["is_default"]) for row in admin.get(PLATFORMS).json()}


def test_odoo_is_the_default_platform(admin):
    assert _state(admin) == {"odoo": (True, True), "woocommerce": (False, False)}


def test_default_platform_can_be_changed_once_enabled(admin):
    assert admin.put(f"{PLATFORMS}/woocommerce/default").status_code == 400
    assert admin.put(f"{PLATFORMS}/woocommerce", json={"is_active": True}).status_code == 200
    assert admin.put(f"{PLATFORMS}/woocommerce/default").status_code == 200

    assert _state(admin) == {"odoo": (True, False), "woocommerce": (True, True)}


def test_default_platform_cannot_be_disabled(admin):
    response = admin.put(f"{PLATFORMS}/odoo", json={"is_active": False})

    assert response.status_code == 400
    assert _state(admin)["odoo"] == (True, True)


def test_disabling_a_platform_does_not_affect_existing_accounts(admin, tenant):
    admin.put(f"{PLATFORMS}/woocommerce", json={"is_active": True})
    admin.put(f"{PLATFORMS}/woocommerce/default")
    admin.put(f"{PLATFORMS}/odoo", json={"is_active": False})

    assert tenant.get("/api/v1/auth/me").status_code == 200


def test_saving_global_settings_keeps_the_default_platform(admin):
    admin.put(f"{PLATFORMS}/woocommerce", json={"is_active": True})
    admin.put(f"{PLATFORMS}/woocommerce/default")
    current = admin.get("/api/v1/admin/settings").json()

    assert admin.put("/api/v1/admin/settings", json={**current, "default_platform": "odoo"}).status_code == 200
    assert _state(admin)["woocommerce"] == (True, True)


@pytest.mark.parametrize("path, body", [("/unknown", {"is_active": True}), ("/unknown/default", None)])
def test_unknown_platform_returns_404(admin, path, body):
    assert admin.put(PLATFORMS + path, json=body).status_code == 404


def test_tenant_cannot_manage_platforms(tenant):
    assert tenant.get(PLATFORMS).status_code == 403
    assert tenant.put(f"{PLATFORMS}/odoo", json={"is_active": False}).status_code == 403

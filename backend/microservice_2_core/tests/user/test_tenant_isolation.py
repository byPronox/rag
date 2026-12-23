import pytest

COMPANY_PATHS = ["config", "products", "dashboard-metrics", "history/chat", "history/messages", "history/search"]


@pytest.mark.parametrize("company_id", ["9", "7", "global", "unknown"])
@pytest.mark.parametrize("path", COMPANY_PATHS)
def test_companies_of_others_or_inactive_are_not_found(tenant, store, path, company_id):
    assert tenant.get(f"/api/v1/user/{path}/{company_id}").status_code == 404


def test_config_of_others_cannot_be_changed(tenant, store):
    assert tenant.put("/api/v1/user/config/9", json={"theme_color": "#000000"}).status_code == 404


@pytest.mark.parametrize("path", COMPANY_PATHS)
def test_same_company_id_never_mixes_tenants_or_companies(tenant, store, path):
    response = tenant.get(f"/api/v1/user/{path}/1", params={"range": "all"})

    assert response.status_code == 200
    for foreign in ("secret", "Secret", "other@shop.com", "Mesa CO", "pregunta de CO"):
        assert foreign not in response.text


@pytest.mark.parametrize("path", [f"{path}/1" for path in COMPANY_PATHS] + ["companies", "models"])
def test_session_is_required(new_client, path):
    assert new_client().get(f"/api/v1/user/{path}").status_code == 401


def test_responses_are_never_cached(tenant):
    headers = tenant.get("/api/v1/auth/me").headers

    assert (headers["Cache-Control"], headers["X-Content-Type-Options"]) == ("no-store", "nosniff")

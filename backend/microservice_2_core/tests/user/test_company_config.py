import pytest

from models.schema import AIModel

USER = "/api/v1/user"
CONFIG = f"{USER}/config/1"
CHANGES = {
    "welcome_message": "¡Hola!",
    "system_prompt": "Vende con amabilidad",
    "selected_llm_model": "openai/gpt-oss-20b",
    "theme_color": "#10b981",
    "chat_icon": "Store",
}


def test_lists_only_the_active_companies_of_the_tenant(tenant, store):
    assert tenant.get(f"{USER}/companies").json() == [
        {"platform": "odoo", "company_id": "2", "name": "Shop CO"},
        {"platform": "odoo", "company_id": "1", "name": "Shop EC"},
    ]


def test_saved_config_is_returned_and_persisted_only_in_that_company(tenant):
    other_company = tenant.get(f"{USER}/config/2").json()

    saved = tenant.put(CONFIG, json=CHANGES)

    assert saved.status_code == 200
    assert saved.json() == {"company_id": "1", **CHANGES} == tenant.get(CONFIG).json()
    assert tenant.get(f"{USER}/config/2").json() == other_company


def test_partial_changes_keep_the_other_values(tenant):
    tenant.put(CONFIG, json=CHANGES)

    assert tenant.put(CONFIG, json={"theme_color": "#000000"}).json() == {
        "company_id": "1", **CHANGES, "theme_color": "#000000"}


def test_instructions_can_be_cleared(tenant):
    assert tenant.put(CONFIG, json={"system_prompt": ""}).json()["system_prompt"] == ""


@pytest.mark.parametrize("change", [
    {"theme_color": "red"},
    {"theme_color": "#8b5cf6;} body{display:none"},
    {"chat_icon": "<script>"},
    {"welcome_message": "   "},
    {"welcome_message": "a" * 501},
    {"system_prompt": "a" * 8001},
])
def test_rejects_invalid_values(tenant, change):
    before = tenant.get(CONFIG).json()

    assert tenant.put(CONFIG, json=change).status_code == 422
    assert tenant.get(CONFIG).json() == before


@pytest.mark.parametrize("model_id", ["disabled-llm", "minilm", "unknown"])
def test_only_enabled_language_models_can_be_selected(tenant, model_id):
    response = tenant.put(CONFIG, json={"selected_llm_model": model_id})

    assert response.status_code == 400
    assert "not available" in response.json()["detail"]


def test_other_values_can_be_saved_if_the_current_model_was_disabled(tenant, db):
    db.get(AIModel, "openai/gpt-oss-20b").is_active = False
    db.commit()

    assert tenant.put(CONFIG, json=CHANGES).status_code == 200


def test_lists_only_enabled_language_models(tenant):
    assert [model["id"] for model in tenant.get(f"{USER}/models").json()] == ["openai/gpt-oss-20b"]

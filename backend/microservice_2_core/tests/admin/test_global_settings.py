import pytest

from models.schema import AIModel, GlobalSetting

SETTINGS = "/api/v1/admin/settings"
CHANGES = {
    "default_llm_model": "openai/gpt-oss-20b",
    "default_welcome_message": "  Welcome!  ",
    "default_system_prompt": "Be kind",
    "supreme_system_prompt": "Only the catalog",
    "maintenance_mode": True,
}


def test_saved_settings_are_returned_and_persisted(admin):
    saved = admin.put(SETTINGS, json=CHANGES)

    assert saved.status_code == 200
    assert saved.json() == admin.get(SETTINGS).json()
    assert saved.json() | CHANGES | {"default_welcome_message": "Welcome!"} == saved.json()


def test_groq_key_never_reaches_the_browser(admin, db):
    assert admin.get(SETTINGS).json()["groq_api_key_hint"] is None

    responses = [
        admin.put(SETTINGS, json={**CHANGES, "groq_api_key": " gsk_secret_9876 "}),
        admin.put(SETTINGS, json={**CHANGES, "groq_api_key": ""}),
        admin.get(SETTINGS),
    ]

    assert db.get(GlobalSetting, 1).groq_api_key == "gsk_secret_9876"
    for response in responses:
        assert response.json()["groq_api_key_hint"] == "9876"
        assert "gsk_secret" not in response.text


@pytest.mark.parametrize("model_id", ["disabled-llm", "minilm", "unknown"])
def test_default_model_must_be_an_active_language_model(admin, model_id):
    response = admin.put(SETTINGS, json={**CHANGES, "default_llm_model": model_id})

    assert response.status_code == 400
    assert admin.get(SETTINGS).json()["maintenance_mode"] is False


def test_other_settings_can_be_saved_if_the_current_model_was_disabled(admin, db):
    db.get(AIModel, "openai/gpt-oss-20b").is_active = False
    db.commit()

    assert admin.put(SETTINGS, json=CHANGES).status_code == 200


def test_settings_are_only_for_administrators(tenant):
    assert tenant.get(SETTINGS).status_code == 403
    assert tenant.put(SETTINGS, json=CHANGES).status_code == 403

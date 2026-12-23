import runpy
from pathlib import Path

import pytest

SETTINGS_FILE = Path(__file__).parents[2] / "config" / "settings.py"
OPTIONAL = (
    "FRONTEND_URLS",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "GROQ_TIMEOUT_SECONDS",
    "INITIAL_ADMIN_EMAIL",
    "INITIAL_ADMIN_PASSWORD",
)


@pytest.fixture
def load_settings(monkeypatch):
    def load(**variables):
        for name in OPTIONAL:
            monkeypatch.delenv(name, raising=False)
        for name, value in {"DATABASE_URL": "postgres://u:p@host/db", "SECRET_KEY": "secret", **variables}.items():
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        return runpy.run_path(str(SETTINGS_FILE))["settings"]

    return load


def test_defaults_with_only_required_variables(load_settings):
    settings = load_settings()

    assert settings.DATABASE_URL == "postgresql://u:p@host/db"
    assert settings.FRONTEND_URLS == []
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 1440
    assert settings.GROQ_TIMEOUT_SECONDS == 15
    assert settings.INITIAL_ADMIN_EMAIL is None


def test_modern_database_url_is_kept(load_settings):
    assert load_settings(DATABASE_URL="postgresql://u:p@host/db").DATABASE_URL == "postgresql://u:p@host/db"


def test_frontend_urls_accepts_a_list(load_settings):
    settings = load_settings(FRONTEND_URLS="https://a.com, https://b.com,")

    assert settings.FRONTEND_URLS == ["https://a.com", "https://b.com"]


def test_cookie_lasts_as_long_as_the_token(load_settings):
    assert load_settings(ACCESS_TOKEN_EXPIRE_MINUTES="60").SESSION_COOKIE_MAX_AGE == 3600


@pytest.mark.parametrize("name", ["DATABASE_URL", "SECRET_KEY"])
def test_missing_required_variable_stops_the_service(load_settings, name):
    with pytest.raises(KeyError, match=name):
        load_settings(**{name: None})

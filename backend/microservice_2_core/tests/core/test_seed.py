from unittest.mock import MagicMock, patch

import pytest

from config.settings import settings
from database.seed import seed_initial_data
from models.schema import GlobalSetting, Platform, User
from security.jwt_handler import verify_password


@pytest.fixture(autouse=True)
def initial_admin(monkeypatch):
    monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", "owner@tienda.com")
    monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", "clave-inicial")


def _run_seed(admin, global_settings):
    session = MagicMock()
    session.query.return_value.filter.return_value.first.return_value = admin
    session.query.return_value.first.return_value = global_settings
    with patch("database.seed.SessionLocal", return_value=session):
        seed_initial_data()
    session.close.assert_called_once()
    return session


def test_seed_creates_admin_platform_and_global_settings_on_empty_database():
    session = _run_seed(admin=None, global_settings=None)

    created_admin, created_platform, created_settings = (call.args[0] for call in session.add.call_args_list)
    assert isinstance(created_admin, User)
    assert created_admin.email == "owner@tienda.com"
    assert verify_password("clave-inicial", created_admin.hashed_password)
    assert created_admin.role == "admin"
    assert isinstance(created_platform, Platform)
    assert (created_platform.id, created_platform.is_active) == ("odoo", True)
    assert isinstance(created_settings, GlobalSetting)
    assert session.commit.call_count == 3


def test_seed_never_logs_the_initial_password(caplog):
    with caplog.at_level("INFO"):
        _run_seed(admin=None, global_settings=MagicMock())

    assert "owner@tienda.com" in caplog.text
    assert "clave-inicial" not in caplog.text


@pytest.mark.parametrize("missing", ["INITIAL_ADMIN_EMAIL", "INITIAL_ADMIN_PASSWORD"])
def test_seed_without_credentials_does_not_create_admin(monkeypatch, caplog, missing):
    monkeypatch.setattr(settings, missing, None)

    session = _run_seed(admin=None, global_settings=MagicMock())

    session.add.assert_not_called()
    assert "INITIAL_ADMIN_EMAIL" in caplog.text


def test_seed_keeps_existing_data():
    session = _run_seed(admin=MagicMock(), global_settings=MagicMock())

    session.add.assert_not_called()
    session.commit.assert_not_called()


def test_seed_error_does_not_stop_the_service():
    session = MagicMock()
    session.query.side_effect = RuntimeError("database down")
    with patch("database.seed.SessionLocal", return_value=session):
        seed_initial_data()

    session.close.assert_called_once()

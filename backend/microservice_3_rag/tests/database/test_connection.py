from unittest.mock import patch

import pytest

from database.connection import engine, get_db


@patch("database.connection.SessionLocal")
def test_get_db_yields_and_closes(session_local):
    generator = get_db()
    assert next(generator) is session_local.return_value
    with pytest.raises(StopIteration):
        next(generator)
    session_local.return_value.close.assert_called_once()


def test_connections_are_checked_before_use():
    assert engine.pool._pre_ping is True

import psycopg2
import pytest

from database.connection import get_db_connection, new_db_connection, reset_db_connection, transaction


def test_worker_reuses_one_connection(db):
    assert get_db_connection() is get_db_connection()
    db.connect.assert_called_once()
    db.closed = True
    get_db_connection()
    assert db.connect.call_count == 2


def test_enrichment_uses_its_own_connection(db):
    get_db_connection()
    new_db_connection()
    assert db.connect.call_count == 2


def test_reset_opens_a_new_connection_even_if_closing_fails(db):
    get_db_connection()
    db.close.side_effect = psycopg2.InterfaceError("already closed")
    reset_db_connection()
    get_db_connection()
    assert db.connect.call_count == 2


def test_transaction_commits(db):
    with transaction() as cur:
        assert cur is db.cur
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_transaction_rolls_back_on_error(db):
    with pytest.raises(ValueError):
        with transaction():
            raise ValueError("boom")
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_lost_connection_is_discarded(db):
    db.rollback.side_effect = psycopg2.InterfaceError("connection lost")
    with pytest.raises(ValueError):
        with transaction():
            raise ValueError("boom")
    get_db_connection()
    assert db.connect.call_count == 2

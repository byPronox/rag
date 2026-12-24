from contextlib import contextmanager

import psycopg2
from pgvector.psycopg2 import register_vector

from config.settings import Config

_connection = None


def new_db_connection():
    connection = psycopg2.connect(
        Config.DATABASE_URL,
        connect_timeout=10,
        keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3,
    )
    register_vector(connection)
    return connection


def get_db_connection():
    global _connection  # pylint: disable=global-statement
    if _connection is None or _connection.closed:
        _connection = new_db_connection()
    return _connection


def reset_db_connection():
    global _connection  # pylint: disable=global-statement
    connection, _connection = _connection, None
    if connection is not None:
        close_quietly(connection)


def close_quietly(connection):
    try:
        connection.close()
    except psycopg2.Error:
        pass


@contextmanager
def transaction():
    connection = get_db_connection()
    try:
        with connection.cursor() as cur:
            yield cur
        connection.commit()
    except Exception:
        try:
            connection.rollback()
        except psycopg2.Error:
            reset_db_connection()
        raise

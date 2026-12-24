from unittest.mock import MagicMock, patch

import pytest

from config.settings import Config
from services import keyword_enrichment
from services.keyword_service import InvalidAnswer, ProviderUnavailable, RateLimited
from tests.conftest import executed

ROWS = [
    (1, 3, "Cama (Verde)", "Mascotas", "Cama cómoda"),
    (2, 3, "Cama (Gris)", "Mascotas", "Cama cómoda"),
    (3, 3, "Rascador", "Gatos", "Para gatos"),
    (4, 3, "Lámpara", "Hogar", "Luz"),
]


@pytest.fixture
def conn():
    connection = MagicMock()
    connection.cur = connection.cursor.return_value.__enter__.return_value
    connection.cur.fetchone.return_value = ("gsk-panel",)
    connection.cur.fetchall.return_value = ROWS
    return connection


@pytest.fixture
def generate():
    with patch.object(keyword_enrichment, "generate_keywords_batch") as batch, \
            patch.object(keyword_enrichment, "embedding_service") as service:
        service.generate_vector.return_value = [0.1]
        yield batch


def _attempts(cur):
    return [params for sql, params in executed(cur) if "keywords_attempts + 1" in sql]


def _saved(cur):
    return [params for sql, params in executed(cur) if "keywords_updated_at" in sql]


def test_variants_with_the_same_content_share_one_question(conn):
    groups = keyword_enrichment.fetch_pending_groups(conn.cur, max_groups=2)
    assert [[variant["variant_id"] for variant in group["variants"]] for group in groups] == [[1, 2], [3]]
    assert groups[0]["prompt"] == {"name": "Cama", "category": "Mascotas", "description": "Cama cómoda"}


def test_keywords_are_saved_and_missing_ones_count_an_attempt(conn, generate):
    generate.return_value = {0: ["colchoneta"], 2: ["luminaria"]}
    with patch.object(Config, "KEYWORDS_BATCH_SIZE", 8):
        assert keyword_enrichment.enrich_pending(conn) == 2
    assert generate.call_args.args[1] == "gsk-panel"
    saved = _saved(conn.cur)
    assert [product["variant_id"] for product in saved] == [1, 2, 4]
    assert saved[0]["search_text"] == "cama verde mascotas colchoneta"
    assert _attempts(conn.cur) == [(3, [3])]


def test_saving_does_not_overwrite_a_product_changed_meanwhile(conn, generate):
    generate.return_value = {0: ["colchoneta"]}
    keyword_enrichment.enrich_pending(conn)
    sql = next(sql for sql, _params in executed(conn.cur) if "keywords_updated_at" in sql)
    assert "search_keywords IS NULL" in sql
    assert "keywords_source_hash = %(keywords_source_hash)s)" in sql


def test_invalid_answer_counts_an_attempt(conn, generate):
    generate.side_effect = InvalidAnswer("not json")
    assert keyword_enrichment.enrich_pending(conn) == 0
    assert _attempts(conn.cur) == [(3, [1, 2]), (3, [3]), (3, [4])]


@pytest.mark.parametrize("error", [RateLimited("429"), ProviderUnavailable("down")])
def test_regression_groq_outage_does_not_use_the_attempts(error, conn, generate):
    generate.side_effect = error
    with pytest.raises(ProviderUnavailable):
        keyword_enrichment.enrich_pending(conn)
    assert not _attempts(conn.cur)


def test_regression_without_api_key_no_transaction_is_left_open(conn, generate):
    conn.cur.fetchone.return_value = (None,)
    with patch.object(Config, "GROQ_API_KEY", ""):
        assert keyword_enrichment.enrich_pending(conn) == 0
    conn.commit.assert_called_once()
    generate.assert_not_called()


def test_api_key_falls_back_to_the_environment(conn, generate):
    conn.cur.fetchone.return_value = None
    generate.return_value = {}
    with patch.object(Config, "GROQ_API_KEY", "gsk-env"):
        keyword_enrichment.enrich_pending(conn)
    assert generate.call_args.args[1] == "gsk-env"


@patch.object(keyword_enrichment, "enrich_pending")
@patch.object(keyword_enrichment, "new_db_connection")
def test_thread_survives_errors(connect, enrich):
    stop = MagicMock()
    stop.is_set.side_effect = [False] * 4 + [True]
    connect.side_effect = [RuntimeError("database down"), MagicMock(closed=False), MagicMock(closed=False)]
    enrich.side_effect = [ProviderUnavailable("429"), RuntimeError("database"), 0]
    keyword_enrichment.run_forever(stop)
    assert (enrich.call_count, connect.call_count, stop.wait.call_count) == (3, 3, 4)


@patch.object(keyword_enrichment.threading, "Thread")
def test_thread_starts_only_when_enabled(thread):
    with patch.object(Config, "KEYWORDS_ENABLED", False):
        keyword_enrichment.start_background_enrichment()
    thread.assert_not_called()
    with patch.object(Config, "KEYWORDS_ENABLED", True):
        keyword_enrichment.start_background_enrichment()
    assert thread.call_args.kwargs["daemon"] is True
    thread.return_value.start.assert_called_once()

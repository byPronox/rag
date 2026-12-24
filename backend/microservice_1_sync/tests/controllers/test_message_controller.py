from unittest.mock import patch

import psycopg2
import pytest
from pika.exceptions import UnroutableError

from config.settings import Config
from services import product_text
from tests.conftest import PRODUCT, executed

TS = 1_700_000_000_000_000


def test_new_product_is_embedded_and_saved(worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), (True,), None, None]

    worker.receive(PRODUCT)

    sql, product = executed(db.cur)[-1]
    assert sql.startswith("INSERT INTO product_embeddings")
    assert (product["variant_id"], product["user_id"], product["company_id"]) == (123, 99, "1")
    assert product["display_name"] == "Product Name"
    assert product["embedding"] == [0.5, 0.5]
    assert product["search_keywords"] is None
    assert product["search_text"] == "product name"
    assert len(product["content_hash"]) == len(product["keywords_source_hash"]) == 64
    vector.assert_called_once_with("Product Name.")
    db.commit.assert_called_once()
    assert worker.acknowledged and not worker.forwarded


def test_unchanged_text_reuses_the_vector(worker, db, vector):
    stored = product_text.compute_content_hash(product_text.build_embedding_text(PRODUCT, "Product Name"))
    db.cur.fetchone.side_effect = [(99,), (True,), (stored, None, None), None]

    worker.receive({**PRODUCT, "price_included": 20.5, "stock": 3})

    sql, product = executed(db.cur)[-1]
    assert sql.startswith("UPDATE product_embeddings")
    assert (product["price_included"], product["stock"]) == (20.5, 3.0)
    vector.assert_not_called()


@pytest.mark.parametrize("sent, saved", [({"allow_out_of_stock_order": True}, True),
                                         ({"allow_out_of_stock_order": False}, False), ({}, False)])
def test_products_sold_without_stock_are_saved_without_a_new_vector(worker, db, vector, sent, saved):
    stored = product_text.compute_content_hash(product_text.build_embedding_text(PRODUCT, "Product Name"))
    db.cur.fetchone.side_effect = [(99,), (True,), (stored, None, None), None]

    worker.receive({**PRODUCT, **sent})

    sql, product = executed(db.cur)[-1]
    assert "allow_out_of_stock_order = %(allow_out_of_stock_order)s" in sql
    assert product["allow_out_of_stock_order"] is saved
    vector.assert_not_called()


def test_regression_new_model_rebuilds_the_vector(worker, db, vector):
    with patch.object(Config, "EMBEDDING_MODEL", "old-model"):
        stored = product_text.compute_content_hash("Product Name.")
    db.cur.fetchone.side_effect = [(99,), (True,), (stored, None, None), None]

    worker.receive(PRODUCT)

    sql, product = executed(db.cur)[-1]
    assert sql.startswith("INSERT INTO product_embeddings")
    assert product["embedding_model"] == Config.EMBEDDING_MODEL
    vector.assert_called_once()


def test_own_keywords_are_reused_without_searching(worker, db, vector):
    source = product_text.compute_keywords_source_hash("Product Name", None, None)
    db.cur.fetchone.side_effect = [(99,), (True,), ("old", ["basurero"], source)]

    worker.receive(PRODUCT)

    assert executed(db.cur)[-1][1]["search_keywords"] == ["basurero"]
    vector.assert_called_once_with("Product Name. basurero.")


def test_changed_content_takes_keywords_from_another_variant_and_resets_attempts(worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), (True,), ("old", ["vieja"], "other"), (["nueva"],)]

    worker.receive(PRODUCT)

    sql, product = executed(db.cur)[-1]
    assert product["search_keywords"] == ["nueva"]
    assert product["search_text"] == "product name nueva"
    assert "THEN 0 ELSE product_embeddings.keywords_attempts" in sql


def test_shared_product_does_not_need_a_company(worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), None, None]

    worker.receive({key: value for key, value in PRODUCT.items() if key != "company_id"})

    assert executed(db.cur)[-1][1]["company_id"] == "global"
    assert not any("user_companies" in sql for sql, _params in executed(db.cur))


def test_new_company_starts_with_the_admin_defaults(worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), None, None, None]

    worker.receive({**PRODUCT, "company_name": None})

    sql, params = executed(db.cur)[2]
    assert sql.startswith("INSERT INTO user_companies")
    assert params == (99, "1", "Company 1")
    for column in ("default_llm_model", "default_welcome_message", "default_system_prompt"):
        assert column in sql


def test_deactivated_company_goes_to_parking(worker, db, vector, feedback):
    db.cur.fetchone.side_effect = [(99,), (False,)]

    worker.receive(PRODUCT)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert feedback.call_args.args == (
        PRODUCT["webhook_url"], 123, "Company 1 is deactivated for this tenant.", "valid_key")


def test_product_without_name_goes_to_parking(worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), (True,)]
    worker.receive({**PRODUCT, "display_name": "[SKU1] "})
    assert worker.forwarded == [(Config.PARKING_QUEUE_NAME, {"x-error": "display_name is empty"})]


def test_delete_leaves_a_version_so_old_events_cannot_restore_the_product(worker, db):
    db.cur.fetchone.side_effect = [(99,), (TS,)]

    worker.receive({"api_key": "k", "action": "delete", "variant_id": 123, "event_ts": TS})

    statements = executed(db.cur)
    assert statements[1][1] == (99, 123, TS)
    assert statements[2] == ("DELETE FROM product_embeddings WHERE variant_id = %s AND user_id = %s", (123, 99))
    db.commit.assert_called_once()


def test_delete_without_event_ts_is_applied(worker, db):
    db.cur.fetchone.return_value = (99,)
    worker.receive({"api_key": "k", "action": "delete", "variant_id": 123})
    assert len(executed(db.cur)) == 2


@pytest.mark.parametrize("message", [{**PRODUCT, "event_ts": 1000},
                                     {"api_key": "k", "action": "delete", "variant_id": 1, "event_ts": 1000}])
def test_regression_old_event_does_not_overwrite_newer_data(message, worker, db, vector):
    db.cur.fetchone.side_effect = [(99,), None]

    worker.receive(message)

    assert len(executed(db.cur)) == 2
    vector.assert_not_called()
    assert worker.acknowledged and not worker.forwarded


def test_companies_handshake(worker, db):
    db.cur.fetchone.return_value = (99,)
    worker.receive({"api_key": "k", "action": "sync_companies",
                    "companies": [{"id": 10, "name": "A"}, {"id": "20", "name": "B"}]})
    assert [params for _sql, params in executed(db.cur)[1:]] == [(99, "10", "A"), (99, "20", "B")]
    db.commit.assert_called_once()


def test_reconcile_removes_orphans_and_leaves_versions(worker, db):
    db.cur.fetchone.return_value = (99,)
    db.cur.fetchall.return_value = [(7,), (8,)]

    worker.receive({"api_key": "k", "action": "reconcile", "variant_ids": [2, 1, 2], "event_ts": TS})

    _auth, delete, versions = executed(db.cur)
    grace = Config.RECONCILE_GRACE_MINUTES * 60 * 1_000_000
    assert delete[1] == (99, [1, 2], TS - grace)
    assert versions[1] == (99, [7, 8], TS)


def test_reconcile_without_orphans(worker, db):
    db.cur.fetchone.return_value = (99,)
    db.cur.fetchall.return_value = []
    worker.receive({"api_key": "k", "action": "reconcile", "variant_ids": [1], "event_ts": TS})
    assert len(executed(db.cur)) == 2


@pytest.mark.parametrize("body", ["not json", "[1, 2]", "null"])
def test_regression_malformed_message_does_not_loop(body, worker, db, feedback):
    worker.receive(body)
    db.connect.assert_not_called()
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert worker.acknowledged
    feedback.assert_called_once()


@pytest.mark.parametrize("api_key, error", [(None, "Missing API Key"), (55, "Missing API Key"), ("x", "Invalid")])
def test_unknown_api_key_goes_to_parking(api_key, error, worker, db, vector, feedback):
    db.cur.fetchone.return_value = None
    worker.receive({**PRODUCT, "api_key": api_key})
    vector.assert_not_called()
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert error in feedback.call_args.args[2]


def test_unknown_api_key_is_rejected_before_reading_the_payload(worker, db, feedback):
    db.cur.fetchone.return_value = None
    worker.receive({"api_key": "x", "action": "unknown"})
    assert "API Key" in feedback.call_args.args[2]


@pytest.mark.parametrize("change, field", [({"action": "invented"}, "invented"), ({"variant_id": "abc"}, "variant_id")])
def test_regression_invalid_payload_is_not_retried(change, field, worker, db, vector, feedback):
    db.cur.fetchone.return_value = (99,)
    worker.receive({**PRODUCT, **change})
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert field in feedback.call_args.args[2]


def test_regression_invalid_webhook_url_does_not_stop_the_worker(worker, db, feedback):
    db.cur.fetchone.return_value = None
    worker.receive({**PRODUCT, "webhook_url": 5})
    assert feedback.call_args.args[0] is None
    assert worker.acknowledged


@pytest.mark.parametrize("error", [psycopg2.DataError("value too long"), psycopg2.IntegrityError("duplicate")])
def test_regression_data_rejected_by_the_database_is_not_retried(error, worker, db, feedback):
    db.cur.fetchone.return_value = (99,)
    db.cur.execute.side_effect = [None, error]
    worker.receive({"api_key": "k", "action": "delete", "variant_id": 1})
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert "Data rejected by the database" in feedback.call_args.args[2]


def test_unexpected_error_is_retried_without_disturbing_odoo(worker, db, feedback):
    db.cur.execute.side_effect = RuntimeError("boom")
    worker.receive(PRODUCT, headers={"x-retry-count": "not a number", "x-other": 1})
    assert worker.forwarded == [(Config.RETRY_QUEUE_NAME, {
        "x-other": 1, "x-retry-count": 1, "x-error": "Processing failure: boom"})]
    db.rollback.assert_called_once()
    feedback.assert_not_called()
    assert worker.acknowledged


def test_unexpected_error_goes_to_parking_after_the_last_retry(worker, db, feedback):
    db.cur.execute.side_effect = RuntimeError("boom")
    worker.receive(PRODUCT, headers={"x-retry-count": Config.MAX_RETRIES})
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    feedback.assert_called_once()


def test_regression_database_outage_does_not_use_normal_retries(worker, db, feedback):
    db.connect.side_effect = psycopg2.OperationalError("server closed the connection")
    worker.receive(PRODUCT, headers={"x-retry-count": 2})
    queue, headers = worker.forwarded[0]
    assert queue == Config.RETRY_QUEUE_NAME
    assert (headers["x-retry-count"], headers["x-infra-retry-count"]) == (2, 1)
    feedback.assert_not_called()


def test_database_outage_that_lasts_too_long_goes_to_parking(worker, db, feedback):
    db.connect.side_effect = psycopg2.OperationalError("down")
    worker.receive(PRODUCT, headers={"x-infra-retry-count": Config.INFRA_MAX_RETRIES})
    assert worker.forwarded[0][0] == Config.PARKING_QUEUE_NAME
    assert "Database unavailable" in feedback.call_args.args[2]


def test_regression_message_is_not_acknowledged_if_the_queue_is_missing(worker, db):
    db.cur.execute.side_effect = RuntimeError("boom")
    worker.channel.basic_publish.side_effect = UnroutableError([])
    with pytest.raises(UnroutableError):
        worker.receive(PRODUCT)
    worker.channel.basic_ack.assert_not_called()


@pytest.mark.parametrize("times, expected", [({"event_ts": 9_000_000}, "sync_lag_ms=1000"),
                                             ({"event_ts": 9_000_000, "saved_at": 4_000_000}, "sync_lag_ms=6000")])
def test_lag_is_measured_from_the_moment_the_product_was_saved(times, expected, worker, db, caplog):
    db.cur.fetchone.side_effect = [(99,), (1,)]
    with patch("controllers.message_controller.time.time_ns", return_value=10_000_000_000), caplog.at_level("INFO"):
        worker.receive({"api_key": "k", "action": "delete", "variant_id": 1, **times})
    assert expected in caplog.text

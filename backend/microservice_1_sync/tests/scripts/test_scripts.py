import runpy
from unittest.mock import MagicMock, patch

import pytest

from config.settings import Config
from scripts import enrich_keywords, replay_parking
from services.keyword_service import ProviderUnavailable, RateLimited


@pytest.fixture
def parking():
    with patch("scripts.replay_parking.pika.BlockingConnection") as connect:
        channel = connect.return_value.channel.return_value
        channel.queue_declare.return_value.method.message_count = 3
        channel.basic_get.side_effect = [
            (MagicMock(delivery_tag=1), MagicMock(headers={"x-error": "e", "x-retry-count": 3, "keep": 1}),
             b'{"action": "sync", "variant_id": 5}'),
            (MagicMock(delivery_tag=2), MagicMock(headers=None), b"not json"),
            (None, None, None),
        ]
        yield channel


def test_replay_moves_the_messages_with_clean_counters(parking, capsys):
    assert replay_parking.main([]) == 2
    sent = [call.kwargs for call in parking.basic_publish.call_args_list]
    assert {message["routing_key"] for message in sent} == {Config.QUEUE_NAME}
    assert sent[0]["properties"].headers == {"keep": 1}
    assert parking.basic_ack.call_count == 2
    assert "action=sync variant=5 | error: e" in capsys.readouterr().out


def test_replay_dry_run_does_not_move_anything(parking):
    assert replay_parking.main(["--dry-run", "--limit", "1"]) == 0
    assert parking.basic_get.call_count == 1
    parking.basic_publish.assert_not_called()
    parking.basic_ack.assert_not_called()


@pytest.fixture
def conn():
    with patch.object(enrich_keywords, "new_db_connection") as connect:
        connect.return_value.cur = connect.return_value.cursor.return_value.__enter__.return_value
        yield connect.return_value


def test_enrich_waits_for_the_rate_limit_and_stops_when_done(conn, capsys):
    with patch.object(enrich_keywords, "enrich_pending", side_effect=[2, RateLimited("429"), 1, 0]), \
            patch.object(enrich_keywords.time, "sleep") as sleep:
        enrich_keywords.main([])
    sleep.assert_called_once_with(Config.KEYWORDS_INTERVAL_SECONDS)
    assert "Finished: 3" in capsys.readouterr().out
    conn.close.assert_called_once()


def test_enrich_stops_if_groq_is_down(conn, capsys):
    with patch.object(enrich_keywords, "enrich_pending", side_effect=ProviderUnavailable("401")) as enrich:
        enrich_keywords.main([])
    enrich.assert_called_once()
    assert "try again later" in capsys.readouterr().out


def test_enrich_can_retry_the_products_without_attempts(conn, capsys):
    conn.cur.rowcount = 12
    with patch.object(enrich_keywords, "enrich_pending", return_value=0):
        enrich_keywords.main(["--retry-failed", "--max-cycles", "1"])
    assert "keywords_attempts = 0" in conn.cur.execute.call_args.args[0]
    assert "12 product(s)" in capsys.readouterr().out


def test_enrich_dry_run_does_not_save(conn, capsys):
    conn.cur.fetchone.return_value = ("key",)
    conn.cur.fetchall.return_value = [(1, 3, "Cubo", "Hogar", "")]
    with patch.object(enrich_keywords, "generate_keywords_batch", return_value={0: ["tacho"]}):
        enrich_keywords.main(["--dry-run"])
    assert "Cubo (1 variant/s): ['tacho']" in capsys.readouterr().out
    conn.commit.assert_not_called()


def test_enrich_dry_run_without_products(conn, capsys):
    conn.cur.fetchall.return_value = []
    enrich_keywords.main(["--dry-run"])
    assert "Nothing to do" in capsys.readouterr().out


@pytest.mark.parametrize("module", ["scripts.replay_parking", "scripts.enrich_keywords"])
def test_scripts_run_from_the_command_line(module):
    with patch("sys.argv", [module, "--help"]), pytest.raises(SystemExit) as finished:
        runpy.run_module(module, run_name="__main__")
    assert finished.value.code == 0

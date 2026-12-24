from unittest.mock import MagicMock, patch

import pytest
from pika.exceptions import AMQPConnectionError, UnroutableError

from config.settings import Config
from services.queue_consumer import message_headers, publish, start_worker


@pytest.fixture
def rabbitmq():
    with patch("services.queue_consumer.pika.BlockingConnection") as connect, \
            patch("services.queue_consumer.time.sleep") as sleep:
        connection = connect.return_value
        connection.connect, connection.sleep = connect, sleep
        connection.queues = connection.channel.return_value
        connection.queues.start_consuming.side_effect = KeyboardInterrupt()
        yield connection


def test_worker_declares_three_queues_and_consumes(rabbitmq):
    on_message = MagicMock()
    start_worker(on_message)
    channel = rabbitmq.queues
    channel.confirm_delivery.assert_called_once()
    declared = {call.kwargs["queue"]: call.kwargs for call in channel.queue_declare.call_args_list}
    assert list(declared) == [Config.QUEUE_NAME, Config.RETRY_QUEUE_NAME, Config.PARKING_QUEUE_NAME]
    assert all(queue["durable"] for queue in declared.values())
    assert declared[Config.RETRY_QUEUE_NAME]["arguments"] == {
        "x-message-ttl": Config.RETRY_DELAY_MS, "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": Config.QUEUE_NAME}
    channel.basic_consume.assert_called_once_with(queue=Config.QUEUE_NAME, on_message_callback=on_message)
    rabbitmq.close.assert_called_once()


def test_worker_reconnects_with_a_growing_wait(rabbitmq):
    rabbitmq.connect.side_effect = [AMQPConnectionError("down")] * 5 + [rabbitmq]
    start_worker(MagicMock())
    assert [call.args[0] for call in rabbitmq.sleep.call_args_list] == [2, 4, 8, 16, 30]


def test_regression_missing_queue_is_declared_again(rabbitmq):
    rabbitmq.queues.start_consuming.side_effect = [UnroutableError([]), SystemExit(0)]
    start_worker(MagicMock())
    assert rabbitmq.queues.queue_declare.call_count == 6


def test_worker_gives_up_after_the_limit(rabbitmq):
    rabbitmq.connect.side_effect = AMQPConnectionError("down")
    with pytest.raises(AMQPConnectionError):
        start_worker(MagicMock(), max_connection_attempts=2)
    rabbitmq.sleep.assert_called_once()


def test_error_while_closing_is_ignored(rabbitmq):
    rabbitmq.close.side_effect = RuntimeError("already closed")
    start_worker(MagicMock())


def test_regression_forwarded_messages_must_reach_a_queue():
    channel = MagicMock()
    publish(channel, "queue", b"{}", {"x": 1})
    sent = channel.basic_publish.call_args.kwargs
    assert sent["mandatory"] is True
    assert (sent["properties"].delivery_mode, sent["properties"].headers) == (2, {"x": 1})


def test_message_headers_are_copied():
    original = {"x": 1}
    copy = message_headers(MagicMock(headers=original))
    copy["y"] = 2
    assert original == {"x": 1}
    assert message_headers(None) == message_headers(MagicMock(headers=None)) == {}

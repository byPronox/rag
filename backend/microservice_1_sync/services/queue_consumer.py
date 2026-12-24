import logging
import time

import pika
from pika.exceptions import AMQPError

from config.settings import Config

log = logging.getLogger("sync.rabbitmq")


def declare_topology(channel):
    channel.queue_declare(queue=Config.QUEUE_NAME, durable=True)
    channel.queue_declare(
        queue=Config.RETRY_QUEUE_NAME,
        durable=True,
        arguments={
            "x-message-ttl": Config.RETRY_DELAY_MS,
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": Config.QUEUE_NAME,
        },
    )
    channel.queue_declare(queue=Config.PARKING_QUEUE_NAME, durable=True)


def message_headers(properties):
    return dict((properties.headers or {}) if properties else {})


def publish(channel, queue, body, headers):
    channel.basic_publish(
        exchange="",
        routing_key=queue,
        body=body,
        properties=pika.BasicProperties(delivery_mode=2, content_type="application/json", headers=headers),
        mandatory=True,
    )


def _close_quietly(connection):
    if connection is not None and connection.is_open:
        try:
            connection.close()
        except Exception:  # pylint: disable=broad-except
            log.debug("RabbitMQ connection was already closed.")


def start_worker(on_message, max_connection_attempts=None):
    attempt = 0
    while True:
        connection = None
        try:
            connection = pika.BlockingConnection(pika.URLParameters(Config.RABBITMQ_URL))
            channel = connection.channel()
            channel.confirm_delivery()
            declare_topology(channel)
            channel.basic_qos(prefetch_count=Config.PREFETCH_COUNT)
            channel.basic_consume(queue=Config.QUEUE_NAME, on_message_callback=on_message)

            attempt = 0
            log.info("RabbitMQ worker running. Listening on '%s' (retry='%s', parking='%s')",
                     Config.QUEUE_NAME, Config.RETRY_QUEUE_NAME, Config.PARKING_QUEUE_NAME)
            channel.start_consuming()

        except (KeyboardInterrupt, SystemExit):
            log.info("Shutdown signal received, closing RabbitMQ connection...")
            _close_quietly(connection)
            return

        except AMQPError as error:
            attempt += 1
            _close_quietly(connection)
            if max_connection_attempts and attempt >= max_connection_attempts:
                log.error("Could not connect to RabbitMQ after %d attempts", attempt)
                raise
            delay = min(30, 2 ** attempt)
            log.warning("RabbitMQ error (%s: %s). Reconnecting in %ss (attempt %d)",
                        type(error).__name__, error, delay, attempt)
            time.sleep(delay)

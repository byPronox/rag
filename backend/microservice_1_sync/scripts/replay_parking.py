import argparse
import json

import pika

from config.settings import Config
from services.queue_consumer import message_headers, publish

RESET_HEADERS = ("x-error", "x-retry-count", "x-infra-retry-count")


def _summary(body):
    try:
        data = json.loads(body)
        return f"action={data.get('action')} variant={data.get('variant_id')}"
    except (AttributeError, ValueError):
        return "invalid JSON"


def _replay(channel, total, dry_run):
    moved = 0
    for _ in range(total):
        method, properties, body = channel.basic_get(queue=Config.PARKING_QUEUE_NAME, auto_ack=False)
        if method is None:
            break
        headers = message_headers(properties)
        print(f"- {_summary(body)} | error: {headers.get('x-error', '')}")
        if dry_run:
            continue
        publish(channel, Config.QUEUE_NAME, body,
                {key: value for key, value in headers.items() if key not in RESET_HEADERS})
        channel.basic_ack(method.delivery_tag)
        moved += 1
    return moved


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay messages from the parking queue.")
    parser.add_argument("--dry-run", action="store_true", help="List messages without moving them.")
    parser.add_argument("--limit", type=int, default=0, help="Maximum number of messages to process.")
    args = parser.parse_args(argv)

    connection = pika.BlockingConnection(pika.URLParameters(Config.RABBITMQ_URL))
    try:
        channel = connection.channel()
        channel.confirm_delivery()
        pending = channel.queue_declare(queue=Config.PARKING_QUEUE_NAME, passive=True).method.message_count
        total = min(pending, args.limit) if args.limit else pending
        print(f"{pending} message(s) in '{Config.PARKING_QUEUE_NAME}'. Processing {total}"
              f"{' (dry run)' if args.dry_run else ''}...")
        moved = _replay(channel, total, args.dry_run)
    finally:
        connection.close()
    print(f"Done. {moved} message(s) moved to '{Config.QUEUE_NAME}'.")
    return moved


if __name__ == "__main__":
    main()

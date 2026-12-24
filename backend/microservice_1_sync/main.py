import logging
import signal
import sys

from config.settings import Config
from controllers.message_controller import process_product_message
from services.keyword_enrichment import start_background_enrichment
from services.queue_consumer import start_worker


def _handle_sigterm(_signum, _frame):
    raise SystemExit(0)


def main():
    logging.basicConfig(
        level=Config.LOG_LEVEL,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
    )
    signal.signal(signal.SIGTERM, _handle_sigterm)
    logging.getLogger("sync").info("Starting RAG Synchronization Microservice...")
    stop_enrichment = start_background_enrichment()
    try:
        start_worker(process_product_message)
    finally:
        stop_enrichment.set()


if __name__ == "__main__":
    main()

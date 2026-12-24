import runpy
import signal
from unittest.mock import patch

import pytest


def test_worker_starts_and_stops_in_order():
    with patch("services.keyword_enrichment.start_background_enrichment") as enrichment, \
            patch("services.queue_consumer.start_worker") as worker, patch("signal.signal") as register:
        runpy.run_module("main", run_name="__main__")
    assert worker.call_args.args[0].__name__ == "process_product_message"
    enrichment.return_value.set.assert_called_once()

    number, handler = register.call_args.args
    assert number == signal.SIGTERM
    with pytest.raises(SystemExit):
        handler(number, None)

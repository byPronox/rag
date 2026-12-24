import json
from unittest.mock import MagicMock, patch

import pytest

from controllers import message_controller
from database import connection
from services import odoo_feedback

PRODUCT = {
    "api_key": "valid_key", "webhook_url": "https://odoo.test/api/rag/feedback", "action": "sync",
    "variant_id": 123, "display_name": "[SKU1] Product Name", "company_id": 1, "company_name": "Test Co",
}


@pytest.fixture(autouse=True)
def clean_state():
    connection.reset_db_connection()
    odoo_feedback._api_key_errors_sent_at.clear()
    odoo_feedback._circuit_breakers.clear()
    yield
    connection.reset_db_connection()


@pytest.fixture
def db():
    with patch("database.connection.psycopg2.connect") as connect, patch("database.connection.register_vector"):
        connect.return_value.closed = False
        connect.return_value.cur = connect.return_value.cursor.return_value.__enter__.return_value
        connect.return_value.connect = connect
        yield connect.return_value


@pytest.fixture
def vector():
    with patch.object(message_controller, "embedding_service") as service:
        service.generate_vector.return_value = [0.5, 0.5]
        yield service.generate_vector


@pytest.fixture
def feedback():
    with patch.object(message_controller, "send_feedback_to_odoo") as send:
        yield send


class Worker:
    def __init__(self):
        self.channel = MagicMock()

    def receive(self, message, headers=None):
        body = message if isinstance(message, (str, bytes)) else json.dumps(message)
        properties = MagicMock(headers=headers) if headers is not None else None
        message_controller.process_product_message(self.channel, MagicMock(delivery_tag=7), properties, body)

    @property
    def forwarded(self):
        return [(call.kwargs["routing_key"], call.kwargs["properties"].headers)
                for call in self.channel.basic_publish.call_args_list]

    @property
    def acknowledged(self):
        return self.channel.basic_ack.call_count == 1


@pytest.fixture
def worker(feedback):
    return Worker()


def executed(cursor):
    return [(" ".join(call.args[0].split()), call.args[1] if len(call.args) > 1 else None)
            for call in cursor.execute.call_args_list]

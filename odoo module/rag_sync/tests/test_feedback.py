import hashlib
import hmac
import json

from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('rag_sync', 'post_install', '-at_install')
class TestFeedback(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('rag_rabbitmq_sync.api_key', 'key-1')
        self.product = self.env['product.product'].create({'name': 'Olla'})

    @mute_logger('odoo.addons.rag_sync.controllers.main')
    def send(self, content, key='key-1'):
        body = content if isinstance(content, bytes) else json.dumps(content).encode()
        return self.url_open('/api/rag/feedback', data=body, headers={
            'Content-Type': 'application/json',
            'X-RAG-Signature': hmac.new(key.encode(), body, hashlib.sha256).hexdigest()}).status_code

    def test_error_is_written_on_the_product_without_html(self):
        self.assertEqual(self.send({'variant_id': self.product.id, 'error': 'bad <script>'}), 200)
        self.assertIn('bad &lt;script&gt;', self.product.message_ids[0].body)

    def test_errors_without_a_product_are_accepted(self):
        for variant_id in (None, 'abc', 999999):
            self.assertEqual(self.send({'variant_id': variant_id, 'error': 'x'}), 200)
        self.assertEqual(self.send({'error': 'Invalid or missing API Key for action sync.'}), 200)

    def test_messages_without_a_valid_signature_are_rejected(self):
        self.assertEqual(self.send({'error': 'x'}, key='other'), 401)
        self.env['ir.config_parameter'].sudo().set_param('rag_rabbitmq_sync.api_key', '')
        self.assertEqual(self.send({'error': 'x'}, key=''), 401)

    def test_unreadable_message_is_rejected(self):
        self.assertEqual(self.send(b'not json'), 400)
        self.assertEqual(self.send(b'[1]'), 400)

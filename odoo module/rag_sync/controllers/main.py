import hashlib
import hmac
import json
import logging

from markupsafe import Markup

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

MAX_ERROR_CHARS = 1000


class RagWebhookController(http.Controller):

    @http.route('/api/rag/feedback', type='http', auth='public', methods=['POST'], csrf=False)
    def rag_feedback(self, **_kwargs):
        body = request.httprequest.get_data()
        if not self._is_signed(body, request.httprequest.headers.get('X-RAG-Signature', '')):
            _logger.warning("RAG feedback rejected: invalid signature from %s", request.httprequest.remote_addr)
            return request.make_json_response({'status': 'unauthorized'}, status=401)
        try:
            data = json.loads(body or b'{}')
            variant_id = data.get('variant_id')
            error = str(data.get('error') or 'Unknown error')[:MAX_ERROR_CHARS]
        except (AttributeError, ValueError):
            _logger.warning("RAG feedback rejected: the message is not valid JSON.")
            return request.make_json_response({'status': 'error'}, status=400)

        _logger.error("RAG Sync Failed for Product ID %s: %s", variant_id, error)
        if 'API Key' in error:
            self._notify_invalid_api_key()
        else:
            self._report_product_error(variant_id, error)
        return request.make_json_response({'status': 'received'})

    def _is_signed(self, body, signature):
        api_key = request.env['ir.config_parameter'].sudo().get_param('rag_rabbitmq_sync.api_key')
        if not api_key:
            return False
        expected = hmac.new(api_key.encode('utf-8'), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected.encode(), signature.encode())

    def _notify_invalid_api_key(self):
        request.env['rag.rabbitmq.sender'].sudo()._rag_notify_admins(
            'RAG AI: invalid API Key',
            'The RAG backend rejected the API Key configured in Settings > RAG AI Sync. '
            'Fix it and then press "Run full resync".',
            throttle_key='invalid_key', every_seconds=3600, sticky=True)

    def _report_product_error(self, variant_id, error):
        label = 'RAG sync'
        product_id = int(variant_id) if str(variant_id).isdigit() else 0
        product = request.env['product.product'].sudo().browse(product_id).exists()
        if product:
            product.message_post(
                body=Markup("<div style='color:red;'><b>⚠️ Error RAG AI:</b> %s</div>") % error)
            label = product.display_name
        request.env['rag.rabbitmq.sender'].sudo()._rag_notify_admins(
            'RAG Sync Error',
            f'{label}: {error} (more errors may follow; see the product chatter or the server log)',
            throttle_key='feedback', every_seconds=60)

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .rabbitmq_sender import DEFAULT_QUEUE


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    rag_sync_active = fields.Boolean(
        string='Enable Automatic Sync',
        config_parameter='rag_rabbitmq_sync.sync_active',
    )
    rag_rabbitmq_url = fields.Char(
        string='RabbitMQ AMQP URL',
        config_parameter='rag_rabbitmq_sync.rabbitmq_url',
        help="Example: amqps://user:pass@railway.app:5672",
    )
    rag_rabbitmq_queue = fields.Char(
        string='Queue Name',
        config_parameter='rag_rabbitmq_sync.rabbitmq_queue',
        default=DEFAULT_QUEUE,
    )
    rag_api_key = fields.Char(
        string='System API Key (Tenant)',
        config_parameter='rag_rabbitmq_sync.api_key',
        help="The unique API Key provided by the RAG Admin Panel.",
    )
    rag_public_base_url = fields.Char(
        string='Public Base URL (Ngrok/Prod)',
        config_parameter='rag_rabbitmq_sync.public_base_url',
        help="External URL to serve images and receive sync errors (e.g., https://my-store.example.com)",
    )
    rag_lang = fields.Selection(
        selection='_rag_installed_languages',
        string='Catalog Language',
        config_parameter='rag_rabbitmq_sync.lang',
        help="Language of the names and descriptions sent to the AI. Empty: default language of the website.",
    )

    @api.model
    def _rag_installed_languages(self):
        return self.env['res.lang'].get_installed()

    @api.model
    def _rag_sync_state(self):
        params = self.env['ir.config_parameter'].sudo()
        return (
            (params.get_param('rag_rabbitmq_sync.sync_active', 'True') or '').lower() == 'true',
            params.get_param('rag_rabbitmq_sync.api_key') or False,
            params.get_param('rag_rabbitmq_sync.lang') or False,
        )

    def get_values(self):
        values = super().get_values()
        values['rag_sync_active'] = self._rag_sync_state()[0]
        return values

    def set_values(self):
        previous = self._rag_sync_state()
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_param(
            'rag_rabbitmq_sync.sync_active', str(self.rag_sync_active))
        self.env['rag.outbox'].enqueue('sync_companies')
        if self._rag_sync_state() != previous:
            self.env['product.product']._rag_full_resync()

    def _rag_notification(self, title, message):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'title': title, 'message': message, 'type': 'success', 'sticky': False},
        }

    def action_rag_test_connection(self):
        self.ensure_one()
        error, pending = self.env['rag.rabbitmq.sender'].check_connection(
            self.rag_rabbitmq_url, self.rag_rabbitmq_queue)
        if error:
            raise UserError(_("RabbitMQ connection failed:\n%s", error))
        return self._rag_notification(
            _('RabbitMQ Connection OK'),
            _("Queue '%(queue)s' is reachable (%(pending)s message(s) waiting). "
              "The API Key is validated by the RAG worker when messages are processed.",
              queue=self.rag_rabbitmq_queue or DEFAULT_QUEUE, pending=pending))

    def action_rag_full_resync(self):
        active, api_key, _lang = self._rag_sync_state()
        if not active:
            raise UserError(_("Enable synchronization and save the settings before running a full resync."))
        if not api_key:
            raise UserError(_("Set the System API Key and save the settings before running a full resync."))
        return self._rag_notification(
            _('RAG Full Resync Queued'),
            _("%s product(s) queued for the AI. Products that no longer exist in Odoo "
              "will be removed from the AI index.", self.env['product.product']._rag_full_resync()))

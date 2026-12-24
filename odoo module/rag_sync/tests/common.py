import json
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from odoo.addons.rag_sync.models.rabbitmq_sender import RabbitMQSender
from odoo.addons.rag_sync.models.rag_outbox import RagOutbox


@tagged('rag_sync', 'post_install', '-at_install')
class RagCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.params = cls.env['ir.config_parameter'].sudo()
        cls.set_params(sync_active='True', api_key='key-1', rabbitmq_url='amqp://test',
                       public_base_url='https://store.test/')
        cls.company = cls.env['website'].search([], limit=1).company_id
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids))
        cls.category = cls.env['product.category'].create({'name': 'Cocina'})
        cls.product = cls.new_product('Olla')
        cls.variant = cls.product.product_variant_id

    def setUp(self):
        super().setUp()
        self.new_transaction()

    @classmethod
    def set_params(cls, **values):
        for key, value in values.items():
            cls.params.set_param(f'rag_rabbitmq_sync.{key}', value)

    @classmethod
    def new_product(cls, name, **values):
        return cls.env['product.template'].create({
            'name': name, 'type': 'product', 'is_published': True, 'sale_ok': True, 'list_price': 10,
            'categ_id': cls.category.id, 'company_id': cls.company.id, 'taxes_id': False, **values,
        })

    def new_transaction(self):
        self.env.flush_all()
        self.env.cr.execute("DELETE FROM rag_outbox")
        self.env.cr.precommit.data.clear()
        self.env.invalidate_all()

    def queued(self):
        self.env.cr.execute("SELECT action, variant_id FROM rag_outbox ORDER BY id")
        return self.env.cr.fetchall()

    def publish(self, error=None):
        published = []

        def publish_batch(_sender, items):
            if error:
                return [], error
            published.extend(json.loads(body) for _key, body in items)
            return [key for key, _body in items], None

        with patch.object(RabbitMQSender, 'publish_batch', publish_batch), \
                patch.object(RagOutbox, '_rag_commit', lambda _outbox: None):
            self.env.flush_all()
            self.env['rag.outbox']._cron_flush()
        return published

    def published_after(self, change):
        self.new_transaction()
        change()
        return self.publish()

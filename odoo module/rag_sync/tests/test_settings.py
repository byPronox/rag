from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tools import file_open

from odoo.addons.rag_sync.models.rabbitmq_sender import RabbitMQSender

from .common import RagCase


class TestSettings(RagCase):

    def save(self, **values):
        self.new_transaction()
        settings = self.env['res.config.settings'].create({})
        settings.write(values)
        settings.set_values()
        return [action for action, _variant_id in self.queued()]

    def test_saving_registers_the_companies(self):
        self.assertEqual(self.save(), ['sync_companies'])
        message, = self.publish()
        self.assertIn({'id': str(self.company.id), 'name': self.company.name}, message['companies'])

    def test_regression_enabling_the_sync_sends_what_changed_meanwhile(self):
        self.assertFalse(self.save(rag_sync_active=False))
        self.product.write({'name': 'Cambiada en pausa'})
        actions = self.save(rag_sync_active=True)
        self.assertEqual((actions[0], actions[-1]), ('sync_companies', 'reconcile'))
        self.assertIn('Cambiada en pausa', [message.get('display_name') for message in self.publish()])
        self.assertEqual(self.save(), ['sync_companies'])

    def test_new_api_key_or_language_sends_the_catalog(self):
        self.assertIn('sync', self.save(rag_api_key='key-2'))
        self.assertIn('sync', self.save(rag_lang='en_US'))

    def test_buttons(self):
        settings = self.env['res.config.settings'].create({})
        self.assertIn('queued', settings.action_rag_full_resync()['params']['message'])
        with patch.object(RabbitMQSender, 'check_connection', return_value=(None, 3)):
            self.assertIn('3 message(s)', settings.action_rag_test_connection()['params']['message'])
        with patch.object(RabbitMQSender, 'check_connection', return_value=('down', 0)), \
                self.assertRaises(UserError):
            settings.action_rag_test_connection()
        self.set_params(api_key='')
        with self.assertRaises(UserError):
            settings.action_rag_full_resync()
        self.set_params(sync_active='False')
        with self.assertRaises(UserError):
            settings.action_rag_full_resync()

    def test_regression_neutralized_copy_does_not_send_anything(self):
        self.product.write({'list_price': 11})
        self.env.flush_all()
        with file_open('rag_sync/data/neutralize.sql') as script:
            self.env.cr.execute(script.read())
        self.env.registry.clear_cache()
        self.env.cr.precommit.data.clear()
        self.product.write({'list_price': 12})
        self.assertFalse(self.queued())
        self.assertFalse(self.params.get_param('rag_rabbitmq_sync.rabbitmq_url'))

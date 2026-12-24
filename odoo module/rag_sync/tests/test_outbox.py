import json
from unittest.mock import MagicMock, patch

from pika.exceptions import AMQPConnectionError, ChannelClosedByBroker, ProbableAuthenticationError

from .common import RagCase


class TestOutbox(RagCase):

    def test_saving_only_registers_the_change(self):
        self.product.write({'list_price': 11})
        row = self.env['rag.outbox'].search([])
        self.assertEqual((row.action, row.variant_id, row.attempts), ('update', self.variant.id, 0))
        self.assertEqual(list(json.loads(row.payload)), ['saved_at'])

    def test_nothing_is_lost_while_rabbitmq_is_down(self):
        self.product.write({'list_price': 11})
        self.assertFalse(self.publish(error='down'))
        row = self.env['rag.outbox'].search([])
        self.assertEqual((row.attempts, row.last_error, row.failed), (1, 'down', False))
        self.product.write({'list_price': 12})
        message, = self.publish()
        self.assertEqual(message['price_included'], 12.0)
        self.assertFalse(self.queued())

    def test_changes_from_several_transactions_send_the_latest_state_once(self):
        self.product.write({'list_price': 11})
        self.env.cr.precommit.data.clear()
        self.product.write({'is_published': False})
        self.env.cr.precommit.data.clear()
        self.product.write({'is_published': True})
        self.assertEqual(len(self.queued()), 3)
        message, = self.publish()
        self.assertEqual((message['action'], message['price_included']), ('update', 11.0))

    def test_messages_queued_by_the_previous_version_are_published(self):
        self.env['rag.outbox'].create({'action': 'sync', 'variant_id': self.variant.id, 'payload': json.dumps({
            'action': 'sync', 'variant_id': self.variant.id, 'display_name': 'Old', 'event_ts': 5})})
        message, = self.publish()
        self.assertEqual((message['display_name'], message['saved_at']), ('Olla', 5))
        self.assertGreater(message['event_ts'], 5)

    def test_regression_change_is_registered_again_after_a_partial_rollback(self):
        savepoint = self.env.cr.savepoint(flush=False)
        self.product.write({'list_price': 11})
        savepoint.rollback()
        self.assertFalse(self.queued())
        self.product.write({'list_price': 12})
        self.assertEqual(self.queued(), [('update', self.variant.id)])

    def test_changes_are_ignored_while_the_sync_is_off_or_has_no_key(self):
        for params in ({'sync_active': 'False'}, {'sync_active': 'True', 'api_key': ''}):
            self.set_params(**params)
            self.product.write({'list_price': 11})
            self.assertFalse(self.queued())

    def test_pending_messages_wait_for_the_api_key(self):
        self.product.write({'list_price': 11})
        self.set_params(api_key='')
        self.assertFalse(self.publish())
        self.assertIn('API Key missing', self.env['rag.outbox'].search([]).last_error)
        self.set_params(api_key='key-2')
        self.assertEqual(self.publish()[0]['api_key'], 'key-2')

    def test_publish_now(self):
        self.product.write({'list_price': 11})
        action = self.env['rag.outbox']._rag_publish_now()
        self.assertIn('1 pending', action['params']['message'])


class TestSender(RagCase):

    def setUp(self):
        super().setUp()
        self.sender = self.env['rag.rabbitmq.sender']
        connect = patch('odoo.addons.rag_sync.models.rabbitmq_sender.pika.BlockingConnection')
        self.connect = connect.start()
        self.addCleanup(connect.stop)
        self.channel = self.connect.return_value.channel.return_value

    def test_messages_are_published_in_one_transaction(self):
        self.assertEqual(self.sender.publish_batch([(1, 'a'), (2, 'b')]), ([1, 2], None))
        self.channel.queue_declare.assert_called_once_with(queue='rag_products_queue', passive=True)
        self.assertEqual(self.channel.basic_publish.call_count, 2)
        self.assertEqual(self.channel.basic_publish.call_args.kwargs['properties'].delivery_mode, 2)
        self.channel.tx_commit.assert_called_once()
        self.connect.return_value.close.assert_called_once()

    def test_failed_transaction_publishes_nothing(self):
        self.channel.tx_commit.side_effect = AMQPConnectionError()
        with self.assertLogs('odoo.addons.rag_sync.models.rabbitmq_sender', 'ERROR'):
            published, error = self.sender.publish_batch([(1, 'a')])
        self.assertFalse(published)
        self.assertIn('Could not connect', error)

    def test_nothing_to_publish_or_missing_url(self):
        self.assertEqual(self.sender.publish_batch([]), ([], None))
        self.set_params(rabbitmq_url='')
        self.assertEqual(self.sender.publish_batch([(1, 'a')]), ([], 'RabbitMQ URL is missing in Settings'))
        self.assertEqual(self.sender.check_connection(), ('RabbitMQ URL is missing in Settings', 0))
        self.connect.assert_not_called()

    def test_check_connection(self):
        self.channel.queue_declare.return_value.method.message_count = 4
        self.assertEqual(self.sender.check_connection(), (None, 4))
        self.connect.return_value.close.side_effect = RuntimeError('closed')
        for exception, text in ((ChannelClosedByBroker(404, 'x'), 'does not exist yet'),
                                (ChannelClosedByBroker(403, 'x'), 'no permission'),
                                (ProbableAuthenticationError(), 'user or password'),
                                (ValueError('other'), 'other')):
            self.channel.queue_declare.side_effect = exception
            self.assertIn(text, self.sender.check_connection()[0])

    def test_repeated_notifications_are_limited(self):
        notify = self.sender._rag_notify_admins
        self.assertTrue(notify('T', 'M', throttle_key='test', every_seconds=60))
        self.assertFalse(notify('T', 'M', throttle_key='test', every_seconds=60))
        self.assertTrue(notify('T', 'M'))
        self.assertIsInstance(self.connect, MagicMock)

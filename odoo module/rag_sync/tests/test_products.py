from unittest.mock import patch

from odoo.addons.rag_sync.models.product_payload import ProductProduct as ProductPayload

from .common import RagCase


class TestProducts(RagCase):

    def test_message_has_every_field_of_the_contract(self):
        message, = self.published_after(lambda: self.product.write({'default_code': 'SKU1'}))
        event_ts, saved_at = message.pop('event_ts'), message.pop('saved_at')
        self.assertGreaterEqual(event_ts, saved_at)
        images = f'https://store.test/web/image/product.template/{self.product.id}/image_'
        self.assertEqual(message, {
            'action': 'update', 'api_key': 'key-1', 'webhook_url': 'https://store.test/api/rag/feedback',
            'variant_id': self.variant.id, 'template_id': self.product.id, 'sku': 'SKU1', 'display_name': 'Olla',
            'company_id': str(self.company.id), 'company_name': self.company.name, 'description': 'Olla',
            'accessories': '', 'alternatives': '', 'category': 'Cocina', 'stock': 0.0,
            'allow_out_of_stock_order': True,
            'website_url': f'https://store.test{self.product.website_url}',
            'image_128_url': f'{images}128', 'image_512_url': f'{images}512', 'image_1920_url': f'{images}1920',
            'currency': self.company.currency_id.name,
            'price_excluded': 10.0, 'price_included': 10.0, 'tax_percent': 0.0,
        })

    def test_message_says_if_the_product_is_sold_without_stock(self):
        for allowed in (False, True):
            message, = self.published_after(lambda allowed=allowed: self.product.write(
                {'allow_out_of_stock_order': allowed}))
            self.assertIs(message['allow_out_of_stock_order'], allowed)

    def test_consumables_are_always_sold_without_stock(self):
        message, = self.published_after(lambda: self.new_product(
            'Tornillo', type='consu', allow_out_of_stock_order=False))
        self.assertEqual((message['stock'], message['allow_out_of_stock_order']), (0.0, True))

    def test_new_product_is_sent(self):
        message, = self.published_after(lambda: self.new_product('Sartén'))
        self.assertEqual((message['action'], message['display_name']), ('create', 'Sartén'))

    def test_products_that_are_not_for_the_store_are_not_sent(self):
        self.assertFalse(self.published_after(lambda: self.new_product('Oculto', is_published=False)))
        self.assertFalse(self.published_after(lambda: self.new_product('Servicio', type='service')))

    def test_irrelevant_change_is_not_sent(self):
        self.product.write({'sequence': 5})
        self.product.with_context(rag_skip_sync=True).write({'list_price': 77})
        self.assertFalse(self.queued())

    def test_several_changes_in_one_transaction_send_one_message(self):
        self.product.write({'list_price': 11})
        self.product.write({'list_price': 12})
        self.assertEqual(len(self.queued()), 1)
        message, = self.publish()
        self.assertEqual(message['price_included'], 12.0)

    def test_hidden_archived_or_deleted_product_is_removed(self):
        for change in (lambda: self.product.write({'is_published': False}),
                       lambda: self.product.write({'is_published': True, 'active': False}),
                       lambda: self.product.write({'active': True, 'sale_ok': False}),
                       self.product.unlink):
            message, = self.published_after(change)
            self.assertEqual((message['action'], message['variant_id']), ('delete', self.variant.id))

    def test_deleted_variant_is_removed(self):
        message, = self.published_after(self.variant.unlink)
        self.assertEqual((message['action'], message['variant_id']), ('delete', self.variant.id))

    def _add_colors(self):
        color = self.env['product.attribute'].create({
            'name': 'Color', 'value_ids': [(0, 0, {'name': 'Rojo'}), (0, 0, {'name': 'Azul'})]})
        self.product.write({'attribute_line_ids': [
            (0, 0, {'attribute_id': color.id, 'value_ids': [(6, 0, color.value_ids.ids)]})]})
        return color

    def test_variants(self):
        messages = self.published_after(self._add_colors)
        removed = [message['variant_id'] for message in messages if message['action'] == 'delete']
        self.assertEqual(removed, self.variant.ids)
        self.assertEqual({message['display_name'] for message in messages if message['action'] != 'delete'},
                         {'Olla (Rojo)', 'Olla (Azul)'})

    def test_extra_price_of_a_variant(self):
        self._add_colors()
        value = self.product.attribute_line_ids.product_template_value_ids[0]
        message, = self.published_after(lambda: value.write({'price_extra': 2}))
        self.assertEqual((message['display_name'], message['price_included']), ('Olla (Rojo)', 12.0))

    def test_regression_renamed_attribute_value_is_sent(self):
        color = self._add_colors()
        message, = self.published_after(lambda: color.value_ids[0].write({'name': 'Vino'}))
        self.assertEqual(message['display_name'], 'Olla (Vino)')

    def test_regression_renamed_category_is_sent(self):
        self.new_product('Otra categoría', categ_id=self.env['product.category'].create({'name': 'Hogar'}).id)
        message, = self.published_after(lambda: self.category.write({'name': 'Hogar y cocina'}))
        self.assertEqual((message['display_name'], message['category']), ('Olla', 'Hogar y cocina'))

    def test_regression_tax_change_is_sent(self):
        group = self.env['account.tax.group'].create({'name': 'IVA', 'country_id': self.env.ref('base.ec').id})
        self.company.account_fiscal_country_id = self.env.ref('base.ec')
        tax = self.env['account.tax'].create({
            'name': 'IVA', 'amount': 12, 'type_tax_use': 'sale', 'tax_group_id': group.id,
            'company_id': self.company.id, 'country_id': self.env.ref('base.ec').id})
        self.product.taxes_id = tax
        message, = self.published_after(lambda: tax.write({'amount': 15}))
        self.assertEqual((message['price_excluded'], message['price_included'], message['tax_percent']),
                         (10.0, 11.5, 15.0))
        self.new_transaction()
        tax.write({'description': 'Impuesto'})
        self.assertFalse(self.queued())

    def test_regression_renamed_product_never_goes_back_to_the_old_name(self):
        self.env['res.lang']._activate_lang('es_EC')
        website = self.env['website'].search([], limit=1)
        spanish = self.env['res.lang']._lang_get('es_EC')
        website.write({'language_ids': [(4, spanish.id)], 'default_lang_id': spanish.id})
        message, = self.published_after(
            lambda: self.product.with_context(lang='es_EC').write({'name': 'Olla nueva'}))
        self.assertEqual(message['display_name'], 'Olla nueva')
        messages = self.published_after(self.env['product.product'].with_context(lang=None)._rag_full_resync)
        self.assertIn('Olla nueva', [message.get('display_name') for message in messages])

        self.set_params(lang='en_US')
        message, = self.published_after(
            lambda: self.product.with_context(lang='es_EC').write({'list_price': 11}))
        self.assertEqual(message['display_name'], 'Olla')

    def test_regression_shared_product_has_one_price(self):
        other = self.env['res.company'].create({'name': 'Colombia'})
        self.env.user.company_ids = [(4, other.id)]
        shared = self.new_product('Compartido', company_id=False)
        messages = [self.published_after(lambda company=company: shared.with_context(
            allowed_company_ids=company.ids).write({'list_price': 12}))[0] for company in (self.company, other)]
        for message in messages:
            for key in ('event_ts', 'saved_at'):
                message.pop(key)
        self.assertEqual(*messages)
        self.assertEqual((messages[0]['company_id'], messages[0]['company_name']), ('global', 'All Companies'))

    def test_accessories_and_alternatives_only_include_the_store(self):
        lid, hidden = self.new_product('Tapa'), self.new_product('Oculto', is_published=False)
        message, = self.published_after(lambda: self.product.write({
            'accessory_product_ids': [(6, 0, (lid | hidden).product_variant_id.ids)],
            'alternative_product_ids': [(6, 0, (lid | hidden | self.product).ids)]}))
        self.assertEqual((message['accessories'], message['alternatives']), ('Tapa', 'Tapa'))

    def test_stock_after_inventory_reservation_and_cancellation(self):
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        quant = self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': self.variant.id, 'location_id': warehouse.lot_stock_id.id, 'inventory_quantity': 5})
        self.assertEqual([message['stock'] for message in self.published_after(quant.action_apply_inventory)], [5.0])
        move = self.env['stock.move'].create({
            'name': 'sale', 'product_id': self.variant.id, 'product_uom_qty': 2,
            'product_uom': self.variant.uom_id.id, 'location_id': warehouse.lot_stock_id.id,
            'location_dest_id': self.env.ref('stock.stock_location_customers').id, 'company_id': self.company.id})
        move._action_confirm()
        self.assertEqual([message['stock'] for message in self.published_after(move._action_assign)], [3.0])
        self.assertEqual([message['stock'] for message in self.published_after(move._action_cancel)], [5.0])

        self.variant.rag_synced_qty = 0
        cron = self.env['product.product']._cron_rag_sync_stock
        self.assertEqual([message['stock'] for message in self.published_after(cron)], [5.0])
        self.assertFalse(self.published_after(cron))

    def test_stock_error_does_not_stop_the_operation(self):
        with patch.object(type(self.env['rag.outbox']), 'enqueue', side_effect=ValueError('boom')), \
                self.assertLogs('odoo.addons.rag_sync.models.stock_move', 'ERROR'):
            self.env['stock.move'].new({'product_id': self.variant.id})._rag_notify_stock()

    def test_manual_export_sends_visible_products_and_removes_the_rest(self):
        hidden = self.new_product('Oculto', is_published=False)
        self.new_transaction()
        action = (self.product | hidden).action_massive_sync_rag()
        self.assertIn('1 product(s) queued', action['params']['message'])
        self.assertEqual({(message['action'], message['variant_id']) for message in self.publish()},
                         {('sync', self.variant.id), ('delete', hidden.product_variant_id.id)})

    def test_full_resync_ends_with_the_list_of_valid_products(self):
        messages = self.published_after(self.env['product.product']._rag_full_resync)
        self.assertEqual(messages[-1]['action'], 'reconcile')
        self.assertIn(self.variant.id, messages[-1]['variant_ids'])
        self.assertEqual({message['variant_id'] for message in messages[:-1]}, set(messages[-1]['variant_ids']))

    def test_regression_one_broken_product_does_not_block_the_rest(self):
        broken = self.new_product('Roto').product_variant_id
        original = ProductPayload._rag_payload

        def payload(product, stock):
            if product == broken:
                raise ValueError('bad data')
            return original(product, stock)

        self.new_transaction()
        (self.product | broken.product_tmpl_id).write({'list_price': 15})
        with patch.object(ProductPayload, '_rag_payload', payload), \
                self.assertLogs('odoo.addons.rag_sync.models.product_payload', 'ERROR'):
            self.assertEqual([message['variant_id'] for message in self.publish()], [self.variant.id])
        row = self.env['rag.outbox'].search([])
        self.assertEqual((row.variant_id, row.failed, row.attempts, row.last_error), (broken.id, True, 1, 'bad data'))
        self.assertFalse(self.publish())

        self.env['product.product']._cron_rag_reconcile()
        self.assertEqual([message['action'] for message in self.publish()], ['update', 'reconcile'])
        self.assertFalse(self.queued())

    def test_stock_is_read_one_by_one_if_the_batch_fails(self):
        original = ProductPayload._rag_stock_by_product

        def stock(products):
            if len(products) > 1:
                raise ValueError('bad data')
            return original(products)

        second = self.new_product('Sartén')
        self.new_transaction()
        (self.product | second).write({'list_price': 15})
        with patch.object(ProductPayload, '_rag_stock_by_product', stock), \
                self.assertLogs('odoo.addons.rag_sync.models.product_payload', 'ERROR'):
            self.assertEqual(len(self.publish()), 2)

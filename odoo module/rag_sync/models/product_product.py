import logging

from odoo import api, fields, models
from odoo.tools import float_compare

_logger = logging.getLogger(__name__)

RAG_PRODUCT_TYPES = ('product', 'consu')
VISIBILITY_FIELDS = {'is_published', 'website_published', 'active', 'sale_ok', 'type', 'detailed_type'}
RAG_TRIGGER_FIELDS = VISIBILITY_FIELDS | {
    'name', 'default_code', 'lst_price', 'list_price', 'description_ecommerce', 'description_sale',
    'categ_id', 'taxes_id', 'company_id', 'image_1920', 'image_variant_1920',
    'accessory_product_ids', 'alternative_product_ids', 'product_template_attribute_value_ids',
    'allow_out_of_stock_order',
}


class ProductProduct(models.Model):
    _inherit = 'product.product'

    rag_synced_qty = fields.Float(string='RAG: last synced stock', copy=False, readonly=True)

    def _rag_is_syncable(self):
        self.ensure_one()
        return bool(self.active and self.is_published and self.sale_ok and self.type in RAG_PRODUCT_TYPES)

    @api.model
    def _rag_search_syncable(self, domain=()):
        return self.env['product.product'].sudo().with_context(active_test=True).search([
            ('is_published', '=', True), ('sale_ok', '=', True), ('type', 'in', RAG_PRODUCT_TYPES), *domain])

    def _rag_enqueue(self, action, remove_hidden=False):
        products = self.sudo()
        syncable = products.filtered(lambda product: product._rag_is_syncable())
        outbox = self.env['rag.outbox']
        outbox.enqueue(action, syncable.ids)
        if remove_hidden:
            outbox.enqueue('delete', (products - syncable).ids)
        return len(syncable)

    def _rag_sync_after_write(self, vals):
        changed = RAG_TRIGGER_FIELDS & set(vals)
        if changed and not self.env.context.get('rag_skip_sync'):
            self.exists()._rag_enqueue('update', remove_hidden=bool(VISIBILITY_FIELDS & changed))

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        if not self.env.context.get('rag_skip_sync'):
            products._rag_enqueue('create')
        return products

    def write(self, vals):
        result = super().write(vals)
        self._rag_sync_after_write(vals)
        return result

    def unlink(self):
        variant_ids = self.ids
        result = super().unlink()
        self.env['rag.outbox'].enqueue('delete', variant_ids)
        return result

    def action_massive_sync_rag(self):
        queued = self._rag_enqueue('sync', remove_hidden=True)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'RAG Sync Queued',
                'message': f'{queued} product(s) queued for the AI. '
                           f'{len(self) - queued} removed from the AI index if present '
                           '(not published, not for sale, discounts, services...).',
                'type': 'success',
                'sticky': False,
            },
        }

    @api.model
    def _rag_full_resync(self):
        products = self._rag_search_syncable()
        self.env['rag.outbox'].enqueue('sync', products.ids)
        self.env['rag.outbox'].enqueue('reconcile')
        return len(products)

    @api.model
    def _cron_rag_sync_stock(self):
        products = self._rag_search_syncable()
        stock = products._rag_stock_by_product()
        changed = products.filtered(
            lambda product: float_compare(stock[product.id], product.rag_synced_qty, precision_digits=2) != 0)
        if not changed:
            return
        self.env['rag.outbox'].enqueue('update', changed.ids)
        self.env.cr.execute("""
            UPDATE product_product AS product SET rag_synced_qty = synced.quantity
            FROM unnest(%s::int[], %s::float8[]) AS synced(id, quantity)
            WHERE product.id = synced.id
        """, (changed.ids, [stock[product_id] for product_id in changed.ids]))
        self.env['product.product'].invalidate_model(['rag_synced_qty'])
        _logger.info("RAG stock sync: %d product(s) queued.", len(changed))

    @api.model
    def _cron_rag_reconcile(self):
        self.env['rag.outbox']._rag_retry_failed()
        self.env['rag.outbox'].enqueue('reconcile')
        _logger.info("RAG reconcile queued.")

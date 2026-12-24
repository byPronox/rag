from odoo import models

from .product_product import RAG_TRIGGER_FIELDS


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def write(self, vals):
        result = super().write(vals)
        if RAG_TRIGGER_FIELDS & set(vals):
            self.with_context(active_test=False).product_variant_ids._rag_sync_after_write(vals)
        return result

    def unlink(self):
        variant_ids = self.with_context(active_test=False).product_variant_ids.ids
        result = super().unlink()
        self.env['rag.outbox'].enqueue('delete', variant_ids)
        return result

    def action_massive_sync_rag(self):
        return self.product_variant_ids.action_massive_sync_rag()

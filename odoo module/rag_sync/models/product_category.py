from odoo import models


class ProductCategory(models.Model):
    _inherit = 'product.category'

    def write(self, vals):
        result = super().write(vals)
        if 'name' in vals:
            products = self.env['product.product']
            products._rag_search_syncable([('categ_id', 'in', self.ids)])._rag_enqueue('update')
        return result

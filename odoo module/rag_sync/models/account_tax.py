from odoo import models

PRICE_FIELDS = {'amount', 'amount_type', 'price_include', 'include_base_amount', 'children_tax_ids', 'active'}


class AccountTax(models.Model):
    _inherit = 'account.tax'

    def write(self, vals):
        result = super().write(vals)
        if PRICE_FIELDS & set(vals):
            taxes = self.sudo().with_context(active_test=False)
            groups = taxes.search([('children_tax_ids', 'in', self.ids)])
            products = self.env['product.product']
            products._rag_search_syncable([('taxes_id', 'in', (taxes | groups).ids)])._rag_enqueue('update')
        return result

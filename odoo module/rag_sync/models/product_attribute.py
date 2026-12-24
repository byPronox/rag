from odoo import models


class ProductAttributeValue(models.Model):
    _inherit = 'product.attribute.value'

    def write(self, vals):
        result = super().write(vals)
        if 'name' in vals:
            products = self.env['product.product']
            products._rag_search_syncable([
                ('product_template_attribute_value_ids.product_attribute_value_id', 'in', self.ids),
            ])._rag_enqueue('update')
        return result


class ProductTemplateAttributeValue(models.Model):
    _inherit = 'product.template.attribute.value'

    def write(self, vals):
        result = super().write(vals)
        if 'price_extra' in vals:
            self.ptav_product_variant_ids._rag_sync_after_write({'lst_price': True})
        return result

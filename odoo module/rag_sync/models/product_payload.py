import logging

from odoo import api, models
from odoo.tools import html2plaintext

from .product_product import RAG_PRODUCT_TYPES

_logger = logging.getLogger(__name__)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model
    def _rag_build_payloads(self, variant_ids):
        payloads, errors = {}, {}
        products = self.env['product.product'].sudo().with_context(active_test=False).browse(variant_ids).exists()
        syncable = products.filtered(lambda product: product._rag_is_syncable())
        for company in [*syncable.company_id, self.env['res.company']]:
            group = syncable.filtered(lambda product, company=company: product.company_id == company)
            group = group._rag_in_store_context(company)
            stock = group._rag_stock_or_none()
            for product in group:
                try:
                    with self.env.cr.savepoint(flush=False):
                        quantities = product._rag_stock_by_product() if stock is None else stock
                        payloads[product.id] = product._rag_payload(quantities[product.id])
                except Exception as error:  # pylint: disable=broad-except
                    _logger.exception("RAG: could not prepare the message for product id=%s.", product.id)
                    errors[product.id] = str(error) or type(error).__name__
        return payloads, errors

    def _rag_in_store_context(self, company):
        websites = self.env['website'].sudo().search([])
        website = websites.filtered(lambda site: site.company_id == company)[:1] or websites[:1]
        company = company or website.company_id or self.env.ref('base.main_company')
        others = self.env['res.company'].sudo().search([('id', '!=', company.id)])
        lang = self.env['ir.config_parameter'].sudo().get_param('rag_rabbitmq_sync.lang')
        return self.sudo().with_context(
            lang=lang or website.default_lang_id.code or self.env.lang,
            allowed_company_ids=[company.id, *others.ids])

    @api.model
    def _rag_base_url(self):
        params = self.env['ir.config_parameter'].sudo()
        url = params.get_param('rag_rabbitmq_sync.public_base_url') or params.get_param('web.base.url') or ''
        return url.rstrip('/')

    def _rag_stock_or_none(self):
        try:
            with self.env.cr.savepoint(flush=False):
                return self._rag_stock_by_product()
        except Exception:  # pylint: disable=broad-except
            _logger.exception("RAG: could not read the stock of the whole batch, reading it product by product.")
            return None

    def _rag_stock_by_product(self):
        stock = dict.fromkeys(self.ids, 0.0)
        storable = self.filtered(lambda product: product.type == 'product')
        for company in [*storable.company_id, self.env['res.company']]:
            products = storable.filtered(lambda product, company=company: product.company_id == company)
            company_ids = company.ids or self.env['res.company'].sudo().search([]).ids
            quantities = products.with_context(
                allowed_company_ids=company_ids)._compute_quantities_dict(None, None, None)
            stock.update({product_id: values['free_qty'] for product_id, values in quantities.items()})
        return stock

    def _rag_variant_name(self):
        self.ensure_one()
        name = self.product_tmpl_id.name or ''
        values = self.product_template_attribute_value_ids.mapped('name')
        return f"{name} ({', '.join(values)})" if values else name

    def _rag_prices(self):
        price = round(self.lst_price, 2)
        company = self.company_id or self.env.company
        taxes = self.taxes_id.filtered(lambda tax: tax.company_id == company)
        if not taxes:
            return {'price_excluded': price, 'price_included': price, 'tax_percent': 0.0}
        amounts = taxes.compute_all(price, self.currency_id, 1.0, product=self)
        percent = sum(taxes.filtered(lambda tax: tax.amount_type == 'percent').mapped('amount'))
        return {
            'price_excluded': round(amounts['total_excluded'], 2),
            'price_included': round(amounts['total_included'], 2),
            'tax_percent': round(percent, 2),
        }

    def _rag_images(self):
        if self.image_variant_1920:
            path, prefix = f"product.product/{self.id}", 'image_variant'
        else:
            path, prefix = f"product.template/{self.product_tmpl_id.id}", 'image'
        return {f'image_{size}_url': f"{self._rag_base_url()}/web/image/{path}/{prefix}_{size}"
                for size in (128, 512, 1920)}

    def _rag_website_url(self):
        url = self.website_url or ''
        return (f"{self._rag_base_url()}{url}" if url.startswith('/') else url) or None

    def _rag_payload(self, stock):
        self.ensure_one()
        company = self.company_id
        accessories = self.accessory_product_ids.filtered(
            lambda product: product != self and product._rag_is_syncable())
        alternatives = self.alternative_product_ids.filtered(
            lambda template: template != self.product_tmpl_id and template.active and template.is_published
            and template.sale_ok and template.type in RAG_PRODUCT_TYPES)
        return {
            'variant_id': self.id,
            'template_id': self.product_tmpl_id.id,
            'sku': self.default_code or None,
            'display_name': self._rag_variant_name(),
            'company_id': str(company.id) if company else 'global',
            'company_name': company.name if company else 'All Companies',
            'description': html2plaintext(
                self.description_ecommerce or self.description_sale or self.name or '').strip(),
            'accessories': ', '.join(product._rag_variant_name() for product in accessories),
            'alternatives': ', '.join(template.name for template in alternatives),
            'category': self.categ_id.name or 'Uncategorized',
            'website_url': self._rag_website_url(),
            'stock': stock,
            'allow_out_of_stock_order': self.type != 'product' or self.allow_out_of_stock_order,
            'currency': self.currency_id.name or 'USD',
            **self._rag_images(),
            **self._rag_prices(),
        }

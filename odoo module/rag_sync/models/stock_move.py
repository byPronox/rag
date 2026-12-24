import logging

from odoo import models

_logger = logging.getLogger(__name__)


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _rag_notify_stock(self):
        try:
            products = self.product_id.filtered(lambda product: product.type == 'product')
            if products:
                with self.env.cr.savepoint():
                    products._rag_enqueue('update')
        except Exception:  # pylint: disable=broad-except
            _logger.exception("RAG: could not queue stock update after a stock operation.")

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        (self | moves)._rag_notify_stock()
        return moves

    def _action_assign(self, force_qty=False):
        result = super()._action_assign(force_qty=force_qty)
        self._rag_notify_stock()
        return result

    def _do_unreserve(self):
        result = super()._do_unreserve()
        self._rag_notify_stock()
        return result

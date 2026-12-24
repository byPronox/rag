import json
import logging
import time

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

BATCH_SIZE = 500
MAX_BATCHES_PER_RUN = 20
ALERT_EVERY_SECONDS = 3600
MAX_ERROR_CHARS = 250


def _now_us():
    return time.time_ns() // 1000


class RagOutbox(models.Model):
    _name = 'rag.outbox'
    _description = 'RAG Sync Outbox'
    _order = 'id'

    payload = fields.Text()
    action = fields.Char(index=True)
    variant_id = fields.Integer(index=True)
    attempts = fields.Integer(default=0)
    failed = fields.Boolean(string='Needs review')
    last_error = fields.Char()

    @api.model
    def _rag_can_enqueue(self):
        params = self.env['ir.config_parameter'].sudo()
        if (params.get_param('rag_rabbitmq_sync.sync_active', 'True') or '').lower() != 'true':
            _logger.debug("RAG Sync disabled in Settings: change not queued.")
            return False
        if not params.get_param('rag_rabbitmq_sync.api_key'):
            _logger.warning("RAG API Key missing in Settings: change not queued.")
            return False
        return True

    @api.model
    def enqueue(self, action, variant_ids=(0,)):
        if not variant_ids or not self._rag_can_enqueue():
            return
        cr = self.env.cr
        queued = cr.precommit.data.setdefault('rag_outbox_rows', {})
        self._rag_forget_rolled_back(queued)
        pending = [variant_id for variant_id in dict.fromkeys(variant_ids)
                   if (variant_id or action) not in queued]
        if not pending:
            return
        cr.execute("""
            INSERT INTO rag_outbox (payload, action, variant_id, attempts,
                                    create_uid, write_uid, create_date, write_date)
            SELECT %s, %s, unnest(%s::int[]), 0, %s, %s, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'
            RETURNING id, variant_id
        """, (json.dumps({'saved_at': _now_us()}), action, pending, self.env.uid, self.env.uid))
        queued.update({variant_id or action: row_id for row_id, variant_id in cr.fetchall()})
        self._rag_trigger_publish()

    @api.model
    def _rag_forget_rolled_back(self, queued):
        if not queued:
            return
        self.env.cr.execute("SELECT id FROM rag_outbox WHERE id = ANY(%s)", (list(queued.values()),))
        alive = {row_id for row_id, in self.env.cr.fetchall()}
        if len(alive) < len(queued):
            for key in [key for key, row_id in queued.items() if row_id not in alive]:
                del queued[key]
            self.env.cr.precommit.data.pop('rag_publish_triggered', None)

    @api.model
    def _rag_trigger_publish(self):
        data = self.env.cr.precommit.data
        if data.get('rag_publish_triggered'):
            return
        cron = self.env.ref('rag_sync.ir_cron_rag_outbox_flush', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()
            data['rag_publish_triggered'] = True

    @api.model
    def _rag_retry_failed(self):
        self.env.cr.execute("UPDATE rag_outbox SET failed = FALSE WHERE failed")
        self.invalidate_model(['failed'])

    @api.model
    def _rag_publish_now(self):
        self._rag_retry_failed()
        self._rag_trigger_publish()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'RAG Outbox',
                'message': f'{self.sudo().search_count([])} pending message(s) will be published in a few seconds.',
                'type': 'info',
                'sticky': False,
            },
        }

    @api.model
    def _rag_group_rows(self, rows):
        groups = {}
        for row_id, action, variant_id, payload in rows:
            stored = json.loads(payload or '{}')
            previous = groups.pop(variant_id or action, None)
            groups[variant_id or action] = {
                'row_ids': (previous['row_ids'] if previous else []) + [row_id],
                'saved_at': previous['saved_at'] if previous else stored.get('saved_at') or stored.get('event_ts'),
                'action': action,
                'variant_id': variant_id,
            }
        return list(groups.values())

    @api.model
    def _rag_build_messages(self, groups, api_key):
        Product = self.env['product.product']
        payloads, errors = Product._rag_build_payloads([
            group['variant_id'] for group in groups if group['variant_id']])
        common = {'api_key': api_key, 'webhook_url': f"{Product._rag_base_url()}/api/rag/feedback"}
        messages, failed = [], []
        for group in groups:
            action, variant_id = group['action'], group['variant_id']
            if variant_id in errors:
                failed.append((group['row_ids'], errors[variant_id]))
                continue
            if action == 'sync_companies':
                companies = self.env['res.company'].sudo().search([])
                content = {'companies': [{'id': str(company.id), 'name': company.name} for company in companies]}
            elif action == 'reconcile':
                content = {'variant_ids': Product._rag_search_syncable().ids}
            elif variant_id in payloads:
                action = 'update' if action == 'delete' else action
                content = payloads[variant_id]
            else:
                action, content = 'delete', {'variant_id': variant_id}
            messages.append((tuple(group['row_ids']), json.dumps({
                'action': action, **content, **common,
                'event_ts': _now_us(), 'saved_at': group['saved_at'],
            }, default=str)))
        return messages, failed

    @api.model
    def _rag_mark_error(self, error, row_ids=None, failed=False):
        self.env.cr.execute("""
            UPDATE rag_outbox SET attempts = attempts + 1, last_error = %s, failed = %s,
                                  write_date = now() AT TIME ZONE 'UTC'
            WHERE failed IS NOT TRUE AND (%s OR id = ANY(%s))
        """, ((error or 'unknown error')[:MAX_ERROR_CHARS], failed, row_ids is None, list(row_ids or [])))
        self.invalidate_model()

    @api.model
    def _rag_delete_published(self, row_ids):
        self.env.cr.execute("""
            DELETE FROM rag_outbox
            WHERE id = ANY(%s) OR (failed AND variant_id > 0 AND variant_id IN (
                SELECT variant_id FROM rag_outbox WHERE id = ANY(%s)))
        """, (row_ids, row_ids))
        self.invalidate_model()

    @api.model
    def _rag_publish_batch(self, api_key, limit=BATCH_SIZE):
        self.env.cr.execute("""
            SELECT id, action, variant_id, payload FROM rag_outbox
            WHERE failed IS NOT TRUE ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED
        """, (limit,))
        rows = self.env.cr.fetchall()
        messages, failed = self._rag_build_messages(self._rag_group_rows(rows), api_key)
        published, error = self.env['rag.rabbitmq.sender'].publish_batch(messages)
        if error:
            self._rag_mark_error(error, [row_id for row_ids, _body in messages for row_id in row_ids])
        else:
            self._rag_delete_published([row_id for row_ids in published for row_id in row_ids])
        for row_ids, build_error in failed:
            self._rag_mark_error(build_error, row_ids, failed=True)
        self.env.invalidate_all()
        return {'rows': len(rows), 'published': len(published), 'failed': len(failed), 'error': error}

    @api.model
    def _cron_flush(self):
        if not self.sudo().search([('failed', '!=', True)], limit=1):
            return
        api_key = self.env['ir.config_parameter'].sudo().get_param('rag_rabbitmq_sync.api_key')
        if not api_key:
            self._rag_mark_error("RAG API Key missing in Settings")
            return

        published = failed = 0
        error = None
        for _batch in range(MAX_BATCHES_PER_RUN):
            result = self._rag_publish_batch(api_key)
            self._rag_commit()
            published += result['published']
            failed += result['failed']
            error = result['error']
            if error or result['rows'] < BATCH_SIZE:
                break
        self._rag_report(published, failed, error)

    @api.model
    def _rag_commit(self):
        self.env.cr.commit()  # pylint: disable=invalid-commit

    @api.model
    def _rag_report(self, published, failed, error):
        sender = self.env['rag.rabbitmq.sender']
        if error:
            sender._rag_notify_admins(
                'RAG AI: RabbitMQ unavailable',
                f'Product changes are waiting in the outbox and will be retried every 5 minutes. {error}',
                throttle_key='rabbitmq', every_seconds=ALERT_EVERY_SECONDS)
        if failed:
            sender._rag_notify_admins(
                'RAG AI: products need review',
                f'{failed} product(s) could not be prepared. See Settings > Technical > RAG Outbox.',
                throttle_key='payload', every_seconds=ALERT_EVERY_SECONDS)
        if published:
            _logger.info("RAG outbox: %d message(s) published to RabbitMQ.", published)

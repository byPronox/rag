DELETE FROM ir_config_parameter
 WHERE key IN ('rag_rabbitmq_sync.rabbitmq_url', 'rag_rabbitmq_sync.api_key');
UPDATE ir_config_parameter SET value = 'False' WHERE key = 'rag_rabbitmq_sync.sync_active';
DELETE FROM rag_outbox;

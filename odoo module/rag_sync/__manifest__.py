{
    'name': 'RAG Sync',
    'version': '17.0.2.1.0',
    'category': 'Integration',
    'summary': 'Multi-tenant synchronization of product variants to RabbitMQ for RAG AI',
    'license': 'LGPL-3',
    'depends': ['account', 'mail', 'product', 'stock', 'website_sale', 'website_sale_stock'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron.xml',
        'views/product_views.xml',
        'views/res_config_settings_views.xml',
        'views/rag_outbox_views.xml',
    ],
    'installable': True,
    'application': False,
    'external_dependencies': {
        'python': ['pika'],
    },
}

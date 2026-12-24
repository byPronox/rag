from config.settings import Config
from schemas.payloads import GLOBAL_COMPANY_ID, PermanentError

_PRODUCT_COLUMNS = (
    "sku", "display_name", "description", "price_excluded", "price_included", "tax_percent", "currency",
    "stock", "allow_out_of_stock_order", "category",
    "website_url", "image_128_url", "image_512_url", "image_1920_url",
    "company_id", "company_name", "accessories", "alternatives", "template_id",
    "search_keywords", "keywords_source_hash", "search_text",
)
_VECTOR_COLUMNS = ("embedding", "content_hash", "embedding_model")

_KEYWORDS_ATTEMPTS = """
    CASE WHEN product_embeddings.keywords_source_hash IS DISTINCT FROM %(keywords_source_hash)s
         THEN 0 ELSE product_embeddings.keywords_attempts END
"""


def _assignments(columns):
    return ", ".join(f"{column} = %({column})s" for column in columns)


def _upsert_sql():
    columns = ("variant_id", "user_id", *_PRODUCT_COLUMNS, *_VECTOR_COLUMNS)
    return f"""
        INSERT INTO product_embeddings ({", ".join(columns)})
        VALUES ({", ".join(f"%({column})s" for column in columns)})
        ON CONFLICT (variant_id, user_id) DO UPDATE SET
            {_assignments(_PRODUCT_COLUMNS + _VECTOR_COLUMNS)}, keywords_attempts = {_KEYWORDS_ATTEMPTS}
    """


_UPSERT_PRODUCT = _upsert_sql()

_UPDATE_PRODUCT = f"""
    UPDATE product_embeddings SET {_assignments(_PRODUCT_COLUMNS)}, keywords_attempts = {_KEYWORDS_ATTEMPTS}
    WHERE variant_id = %(variant_id)s AND user_id = %(user_id)s
"""

_UPSERT_COMPANY = """
    INSERT INTO user_companies (user_id, platform, platform_company_id, company_name,
                                selected_llm_model, welcome_message, system_prompt)
    SELECT company.*, defaults.default_llm_model, defaults.default_welcome_message, defaults.default_system_prompt
    FROM (SELECT CAST(%s AS INTEGER), 'odoo', CAST(%s AS VARCHAR), CAST(%s AS VARCHAR)) AS company
    LEFT JOIN global_settings AS defaults ON defaults.id = 1
    ON CONFLICT (user_id, platform, platform_company_id) DO UPDATE SET company_name = EXCLUDED.company_name
"""


def authenticate_tenant(cur, api_key, action):
    if not api_key:
        raise PermanentError(f"Missing API Key for action {action}.")
    cur.execute("""
        SELECT uc.user_id
        FROM user_configs uc
        JOIN users u ON u.id = uc.user_id
        WHERE uc.system_api_key = %s AND uc.is_active = TRUE AND u.is_active = TRUE
    """, (api_key,))
    row = cur.fetchone()
    if not row:
        raise PermanentError(f"Invalid or missing API Key for action {action}.")
    return row[0]


def register_company(cur, user_id, company_id, company_name):
    cur.execute(_UPSERT_COMPANY, (user_id, company_id, company_name))


def ensure_company(cur, user_id, company_id, company_name):
    if company_id == GLOBAL_COMPANY_ID:
        return
    cur.execute("""
        SELECT is_active FROM user_companies
        WHERE user_id = %s AND platform = 'odoo' AND platform_company_id = %s
    """, (user_id, company_id))
    row = cur.fetchone()
    if row is None:
        register_company(cur, user_id, company_id, company_name or f"Company {company_id}")
    elif not row[0]:
        raise PermanentError(f"Company {company_id} is deactivated for this tenant.")


def claim_version(cur, user_id, variant_id, event_ts):
    if event_ts is None:
        return True
    cur.execute("""
        INSERT INTO product_sync_versions (user_id, variant_id, source_ts)
        VALUES (%s, %s, %s)
        ON CONFLICT (user_id, variant_id) DO UPDATE
            SET source_ts = EXCLUDED.source_ts, updated_at = CURRENT_TIMESTAMP
            WHERE product_sync_versions.source_ts <= EXCLUDED.source_ts
        RETURNING source_ts
    """, (user_id, variant_id, event_ts))
    return cur.fetchone() is not None


def delete_product(cur, user_id, variant_id):
    cur.execute("DELETE FROM product_embeddings WHERE variant_id = %s AND user_id = %s", (variant_id, user_id))


def find_product(cur, user_id, variant_id):
    cur.execute("""
        SELECT content_hash, search_keywords, keywords_source_hash FROM product_embeddings
        WHERE variant_id = %s AND user_id = %s
    """, (variant_id, user_id))
    return cur.fetchone() or (None, None, None)


def find_keywords(cur, user_id, source_hash):
    cur.execute("""
        SELECT search_keywords FROM product_embeddings
        WHERE user_id = %s AND keywords_source_hash = %s AND search_keywords IS NOT NULL
        LIMIT 1
    """, (user_id, source_hash))
    row = cur.fetchone()
    return row[0] if row else None


def update_product(cur, product):
    cur.execute(_UPDATE_PRODUCT, product)


def upsert_product(cur, product):
    cur.execute(_UPSERT_PRODUCT, product)


def remove_orphans(cur, user_id, valid_ids, event_ts):
    keep_newer_than = event_ts - Config.RECONCILE_GRACE_MINUTES * 60 * 1_000_000
    cur.execute("""
        DELETE FROM product_embeddings pe
        WHERE pe.user_id = %s
          AND pe.variant_id NOT IN (SELECT unnest(%s::int[]))
          AND NOT EXISTS (
              SELECT 1 FROM product_sync_versions v
              WHERE v.user_id = pe.user_id
                AND v.variant_id = pe.variant_id
                AND v.source_ts > %s
          )
        RETURNING pe.variant_id
    """, (user_id, valid_ids, keep_newer_than))
    removed = [row[0] for row in cur.fetchall()]
    if removed:
        cur.execute("""
            INSERT INTO product_sync_versions (user_id, variant_id, source_ts)
            SELECT %s, unnest(%s::int[]), %s
            ON CONFLICT (user_id, variant_id) DO UPDATE
                SET source_ts = EXCLUDED.source_ts, updated_at = CURRENT_TIMESTAMP
                WHERE product_sync_versions.source_ts <= EXCLUDED.source_ts
        """, (user_id, removed, event_ts))
    return removed


def groq_api_key(cur):
    cur.execute("SELECT groq_api_key FROM global_settings WHERE id = 1")
    row = cur.fetchone()
    return (row[0] if row else None) or Config.GROQ_API_KEY or None


def products_without_keywords(cur, limit):
    cur.execute("""
        SELECT variant_id, user_id, display_name, category, description
        FROM product_embeddings
        WHERE search_keywords IS NULL AND keywords_attempts < %s
        ORDER BY user_id, template_id NULLS LAST, variant_id
        LIMIT %s
    """, (Config.KEYWORDS_MAX_ATTEMPTS, limit))
    return cur.fetchall()


def save_keywords(cur, product):
    cur.execute("""
        UPDATE product_embeddings SET
            search_keywords = %(search_keywords)s, keywords_source_hash = %(keywords_source_hash)s,
            search_text = %(search_text)s, embedding = %(embedding)s, content_hash = %(content_hash)s,
            embedding_model = %(embedding_model)s, keywords_updated_at = CURRENT_TIMESTAMP
        WHERE variant_id = %(variant_id)s AND user_id = %(user_id)s AND search_keywords IS NULL
          AND (keywords_source_hash IS NULL OR keywords_source_hash = %(keywords_source_hash)s)
    """, product)


def count_failed_attempt(cur, user_id, variant_ids):
    cur.execute("""
        UPDATE product_embeddings SET keywords_attempts = keywords_attempts + 1
        WHERE user_id = %s AND variant_id = ANY(%s) AND search_keywords IS NULL
    """, (user_id, variant_ids))


def reset_failed_attempts(cur):
    cur.execute("""
        UPDATE product_embeddings SET keywords_attempts = 0
        WHERE search_keywords IS NULL AND keywords_attempts > 0
    """)
    return cur.rowcount

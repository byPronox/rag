from sqlalchemy import and_, func, not_, or_
from sqlalchemy.orm import Query, Session

from database.queries import Page, Scope, contains_text
from models.schema import ProductEmbedding, ProductSyncVersion

SHARED_COMPANY_ID = "global"
IS_AVAILABLE = or_(ProductEmbedding.stock > 0, ProductEmbedding.allow_out_of_stock_order)
OUT_OF_STOCK = and_(ProductEmbedding.stock <= 0, not_(ProductEmbedding.allow_out_of_stock_order))
SYNC_VERSION = and_(
    ProductSyncVersion.user_id == ProductEmbedding.user_id,
    ProductSyncVersion.variant_id == ProductEmbedding.variant_id,
)


def _catalog(db: Session, scope: Scope, *columns) -> Query:
    return db.query(*columns).select_from(ProductEmbedding).outerjoin(ProductSyncVersion, SYNC_VERSION).filter(
        ProductEmbedding.user_id == scope.user_id,
        ProductEmbedding.company_id.in_([scope.company_id, SHARED_COMPANY_ID]),
    )


def catalog_summary(db: Session, scope: Scope) -> dict:
    products, indexed, enriched, out_of_stock, last_sync_at = _catalog(
        db, scope,
        func.count(ProductEmbedding.variant_id),
        func.count(ProductEmbedding.embedding),
        func.count(ProductEmbedding.search_keywords),
        func.count(ProductEmbedding.variant_id).filter(OUT_OF_STOCK),
        func.max(ProductSyncVersion.updated_at),
    ).one()
    return {
        "products": products,
        "indexed": indexed,
        "enriched": enriched,
        "out_of_stock": out_of_stock,
        "last_sync_at": last_sync_at,
    }


def catalog_products(
    db: Session, scope: Scope, page: Page, search: str | None = None, in_stock: bool | None = None,
) -> dict:
    products = _catalog(
        db, scope,
        ProductEmbedding.variant_id,
        ProductEmbedding.sku,
        ProductEmbedding.display_name.label("name"),
        ProductEmbedding.description,
        ProductEmbedding.price_included.label("price"),
        ProductEmbedding.currency,
        ProductEmbedding.stock,
        ProductEmbedding.allow_out_of_stock_order,
        ProductEmbedding.category,
        ProductEmbedding.website_url,
        ProductEmbedding.image_128_url,
        ProductEmbedding.search_keywords.label("keywords"),
        ProductEmbedding.embedding.isnot(None).label("is_indexed"),
        (ProductEmbedding.company_id == SHARED_COMPANY_ID).label("is_shared"),
        ProductSyncVersion.updated_at.label("synced_at"),
    )
    if search:
        products = products.filter(or_(
            contains_text(ProductEmbedding.display_name, search),
            contains_text(ProductEmbedding.category, search),
            contains_text(ProductEmbedding.sku, search),
        ))
    if in_stock is not None:
        products = products.filter(IS_AVAILABLE if in_stock else OUT_OF_STOCK)

    rows = page.of(products.order_by(ProductEmbedding.display_name, ProductEmbedding.variant_id))
    return {
        "total": products.count(),
        "summary": catalog_summary(db, scope),
        "items": [row._asdict() for row in rows],
    }

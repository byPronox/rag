from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from api.deps import CurrentTenant, DbSession, get_active_company
from api.schemas import ProductClickRequest

router = APIRouter()


@router.post(
    "/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Registrar que un comprador fue a la página de un producto en la tienda",
)
def register_product_click(request: ProductClickRequest, db: DbSession, tenant: CurrentTenant):
    user_id = tenant["user_id"]
    get_active_company(db, user_id, request.company_id)
    saved = db.execute(text("""
        INSERT INTO product_clicks (user_id, company_id, session_id, variant_id, product_name, source)
        SELECT user_id, :company_id, :session_id, variant_id, trim(display_name), :source
        FROM product_embeddings
        WHERE user_id = :user_id AND company_id IN (:company_id, 'global') AND variant_id = :variant_id
    """), {"user_id": user_id, **request.model_dump()})
    if not saved.rowcount:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    db.commit()

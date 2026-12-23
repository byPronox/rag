import pytest

PRODUCTS = "/api/v1/user/products/1"


def test_catalog_includes_shared_products_and_sync_status(tenant, store):
    page = tenant.get(PRODUCTS).json()

    assert page["total"] == 3
    summary = page["summary"]
    assert (summary["products"], summary["indexed"], summary["enriched"], summary["out_of_stock"]) == (3, 2, 1, 1)
    lamp, chair, card = page["items"]
    assert (lamp["name"], lamp["sku"], lamp["price"], lamp["keywords"]) == ("Lámpara de pie", "LAM-1", 11.2, ["foco"])
    assert lamp["synced_at"] == summary["last_sync_at"] is not None
    assert (chair["is_indexed"], chair["synced_at"], chair["sku"]) == (False, None, None)
    assert (card["name"], card["is_shared"], lamp["is_shared"]) == ("Tarjeta de regalo", True, False)


@pytest.mark.parametrize("params, names", [
    ({"search": "lampara"}, ["Lámpara de pie"]),
    ({"search": "ILUMINACION"}, ["Lámpara de pie"]),
    ({"search": "lam-1"}, ["Lámpara de pie"]),
    ({"search": "%"}, []),
    ({"in_stock": False}, ["Silla"]),
    ({"in_stock": True, "page": 2, "page_size": 1}, ["Tarjeta de regalo"]),
])
def test_catalog_filters_and_pages(tenant, store, params, names):
    assert [item["name"] for item in tenant.get(PRODUCTS, params=params).json()["items"]] == names

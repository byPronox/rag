from unittest.mock import patch

import pytest

from config.settings import Config
from services import product_text


@pytest.fixture
def version():
    with patch.object(Config, "EMBED_TEXT_VERSION", "v4"):
        yield lambda value: setattr(Config, "EMBED_TEXT_VERSION", value)


def test_regression_text_v1_keeps_the_original_format(version):
    version("v1")
    data = {"company_name": "Gudyz", "category": "Juguetes", "price_included": 11.5, "currency": "USD",
            "tax_percent": 15, "price_excluded": 10, "description": "Juguete resistente",
            "accessories": "Pelota", "alternatives": "Cuerda"}
    assert product_text.build_embedding_text(data, "Mordedor") == (
        "Company: Gudyz. Product: Mordedor. Category: Juguetes. "
        "Price: 11.5 USD (Final price including 15% tax). "
        "Base price without tax is 10 USD. "
        "Description: Juguete resistente. "
        "Accessories for this product: Pelota. "
        "Alternative products: Cuerda."
    )


def test_text_v2_has_no_company_price_or_html(version):
    version("v2")
    data = {"company_name": "Gudyz", "category": "Juguetes", "price_included": 11.5,
            "description": "<p>Juguete <b>resistente</b></p>", "accessories": "Pelota", "alternatives": "Cuerda"}
    assert product_text.build_embedding_text(data, "Mordedor") == (
        "Product: Mordedor. Category: Juguetes. Description: Juguete resistente. "
        "Accessories for this product: Pelota. Alternative products: Cuerda."
    )
    assert product_text.build_embedding_text({}, "Mordedor") == "Product: Mordedor. Category: . Description: ."


def test_text_v3_cleans_markup_and_technical_sheet(version):
    version("v3")
    data = {"category": "Oficina", "description": (
        "*• Iluminación RGB:* lámpara de 358 colores.\n\n*ESPECIFICACIONES:*\nLongitud: 129.54cm.")}
    assert product_text.build_embedding_text(data, "Lámpara", ["ignored"]) == \
        "Lámpara. Oficina. Iluminación RGB: lámpara de 358 colores."


def test_text_v4_puts_keywords_before_the_description(version):
    data = {"category": "Oficina", "description": "*• Sensor de movimiento.* Muy útil."}
    assert product_text.build_embedding_text(data, "Cubo de basura", ["basurero", "trash can"]) == \
        "Cubo de basura. Oficina. basurero, trash can. Sensor de movimiento. Muy útil."


def test_description_equal_to_the_name_is_not_repeated(version):
    assert product_text.build_embedding_text({"description": "CUBO"}, "Cubo") == "Cubo."


def test_long_descriptions_are_cut_at_a_word():
    with patch.object(Config, "EMBED_DESCRIPTION_CHARS", 100):
        text = product_text.clean_description("palabra " * 200)
    assert len(text) <= 100 and text.endswith("palabra")


def test_hash_changes_with_the_model_and_the_text_version(version):
    base = product_text.compute_content_hash("texto")
    version("v3")
    other_version = product_text.compute_content_hash("texto")
    with patch.object(Config, "EMBEDDING_MODEL", "other"):
        other_model = product_text.compute_content_hash("texto")
    assert len({base, other_version, other_model}) == 3


def test_variants_share_the_keywords_hash():
    green = product_text.compute_keywords_source_hash("Cama ortopédica (Verde)", "Mascotas", "Cama")
    assert green == product_text.compute_keywords_source_hash("Cama ortopédica (Gris)", "Mascotas", "Cama")
    assert green != product_text.compute_keywords_source_hash("Cama ortopédica (Gris)", "Mascotas", "Otra")


def test_search_text_is_normalized():
    assert product_text.build_search_text("Audífonos Pro", "Tecnología", ["auriculares", "earbuds"]) == \
        "audifonos pro tecnologia auriculares earbuds"

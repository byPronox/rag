import pytest

from schemas.payloads import PayloadError, PermanentError, validate_payload
from tests.conftest import PRODUCT


@pytest.mark.parametrize("value, expected", [(False, "global"), ("False", "global"), (None, "global"),
                                             ("", "global"), ("global", "global"), (3, "3"), (" 7 ", "7")])
def test_company_id_is_normalized(value, expected):
    assert validate_payload({**PRODUCT, "company_id": value})["company_id"] == expected


@pytest.mark.parametrize("value, expected", [(5, 5), ("8", 8), (False, None), (None, None), ("abc", None)])
def test_template_id_is_normalized(value, expected):
    assert validate_payload({**PRODUCT, "template_id": value})["template_id"] == expected


@pytest.mark.parametrize("field, value", [
    ("price_included", 150_000_000), ("price_excluded", -1), ("tax_percent", 1000), ("category", "x" * 101),
    ("sku", "x" * 101), ("display_name", ""), ("variant_id", 0), ("variant_id", 3_000_000_000), ("event_ts", 0),
])
def test_values_the_database_would_reject_are_invalid(field, value):
    with pytest.raises(PayloadError, match=field) as error:
        validate_payload({**PRODUCT, field: value})
    assert isinstance(error.value, PermanentError)


@pytest.mark.parametrize("message", [
    {"action": "delete", "variant_id": 5},
    {"action": "sync_companies", "companies": [{"id": 1, "name": "A"}]},
    {"action": "reconcile", "variant_ids": [1, 2], "event_ts": 1_700_000_000_000_000},
])
def test_other_messages_from_odoo_are_valid(message):
    assert validate_payload(message)["action"] == message["action"]


@pytest.mark.parametrize("message", [
    {"action": "reconcile", "variant_ids": [1]}, {"action": "reconcile", "variant_ids": "1,2", "event_ts": 5},
    {"action": "sync_companies"}, {"action": "delete"}, {"action": "other"}, {"action": ["sync"]}, {},
])
def test_incomplete_messages_are_invalid(message):
    with pytest.raises(PayloadError):
        validate_payload(message)

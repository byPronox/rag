import pytest

HISTORY = "/api/v1/user/history"


def test_conversations_are_grouped_and_paged(tenant, store):
    page = tenant.get(f"{HISTORY}/chat/1", params={"range": "all", "page_size": 1}).json()

    assert page["total"] == 2
    assert [(item["session_id"], item["messages"], item["last_question"]) for item in page["items"]] == [
        ("s1", 4, "¿Y sillas?")]


def test_conversation_messages_in_order(tenant, store):
    page = tenant.get(f"{HISTORY}/messages/1", params={"session_id": "s1"}).json()

    assert [(item["role"], item["message"]) for item in page["items"]] == [
        ("user", "¿Tienen lámparas?"), ("assistant", "Sí, la de pie"), ("user", "¿Y sillas?"), ("assistant", "Una")]


@pytest.mark.parametrize("params, total", [
    ({"search": "LA DE PIE"}, 1), ({"search": "lampara"}, 1), ({"search": "nada"}, 0), ({"range": "24h"}, 1)])
def test_conversations_can_be_searched_by_content(tenant, store, params, total):
    assert tenant.get(f"{HISTORY}/chat/1", params=params).json()["total"] == total


def test_searches_report_their_results(tenant, store):
    items = tenant.get(f"{HISTORY}/search/1").json()["items"]

    assert [(item["query"], item["results"], item["similarity"], item["latency_ms"]) for item in items] == [
        ("lampara", 2, 80, 40), ("olla", 0, None, 40)]


def test_searches_without_results(tenant, store):
    items = tenant.get(f"{HISTORY}/search/1", params={"has_results": False}).json()["items"]

    assert [item["query"] for item in items] == ["olla"]

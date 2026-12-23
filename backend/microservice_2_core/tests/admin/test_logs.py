from datetime import datetime, timedelta, timezone

import pytest

from models.schema import ChatHistory, SearchHistory, User

LOGS = "/api/v1/admin/logs"
NOW = datetime.now(timezone.utc)
TENANT_ID = 2
OTHER_ID = 3


def _chat(session, minutes_ago, question, answer="Claro", user_id=TENANT_ID, company_id="1"):
    created_at = NOW - timedelta(minutes=minutes_ago)
    common = {"session_id": session, "user_id": user_id, "company_id": company_id, "created_at": created_at}
    return [
        ChatHistory(role="user", message=question, tokens_used=0, latency_ms=0, **common),
        ChatHistory(role="assistant", message=answer, tokens_used=100, latency_ms=900, **common),
    ]


def _search(minutes_ago, query, results=3, score=0.812, user_id=TENANT_ID):
    return SearchHistory(user_id=user_id, company_id="2", query_text=query, results_count=results, top_score=score,
                         latency_ms=40, created_at=NOW - timedelta(minutes=minutes_ago))


@pytest.fixture
def history(db):
    db.add(User(id=OTHER_ID, email="other@shop.com", hashed_password="x", role="user"))
    db.commit()
    for messages in (
        _chat("s1", 30 * 24 * 60, "hola"),
        _chat("s1", 5, "tienen silla?", "Sí, la silla Pro"),
        _chat("s2", 10, "lampara"),
        _chat("s1", 20, "cama", user_id=OTHER_ID, company_id="9"),
        _chat("old", 20 * 24 * 60, "vieja"),
    ):
        db.add_all(messages)
        db.commit()
    db.add_all([
        _search(1, "silla 100%"),
        _search(2, "olla", results=0, score=None),
        _search(3, "mesa", results=None, score=None),
        _search(4, "silla", user_id=OTHER_ID),
        _search(20 * 24 * 60, "vieja"),
    ])
    db.commit()


def test_chat_logs_group_messages_by_session_and_tenant(admin, history):
    page = admin.get(f"{LOGS}/chats").json()

    assert page["total"] == 3
    assert page["latest_at"] == page["items"][0]["last_at"]
    assert [(item["email"], item["session_id"], item["messages"], item["tokens"]) for item in page["items"]] == [
        ("tenant@shop.com", "s1", 4, 200), ("tenant@shop.com", "s2", 2, 100), ("other@shop.com", "s1", 2, 100)]
    assert page["items"][0]["last_question"] == "tienen silla?"
    assert [item["company"] for item in page["items"]] == ["Shop EC", "Shop EC", None]


def test_chat_logs_search_in_questions_and_answers(admin, history):
    page = admin.get(f"{LOGS}/chats", params={"search": " SILLA PRO "}).json()

    assert [(item["session_id"], item["messages"]) for item in page["items"]] == [("s1", 4)]


@pytest.mark.parametrize("params, total", [
    ({"range": "all"}, 4), ({"user_id": OTHER_ID}, 1), ({"user_id": 999}, 0), ({"search": "nada"}, 0)])
def test_chat_logs_filters(admin, history, params, total):
    assert admin.get(f"{LOGS}/chats", params=params).json()["total"] == total


def test_conversation_is_complete_and_isolated_by_tenant(admin, history):
    page = admin.get(f"{LOGS}/messages", params={"user_id": TENANT_ID, "session_id": "s1", "range": "all"}).json()

    assert [(item["role"], item["message"]) for item in page["items"]] == [
        ("user", "hola"), ("assistant", "Claro"), ("user", "tienen silla?"), ("assistant", "Sí, la silla Pro")]
    assert (page["items"][3]["tokens"], page["items"][3]["latency_ms"]) == (100, 900)


def test_messages_include_the_whole_conversation_that_matches(admin, history):
    page = admin.get(f"{LOGS}/messages", params={"search": "silla pro"}).json()

    assert page["total"] == 4
    assert {(item["email"], item["session_id"]) for item in page["items"]} == {("tenant@shop.com", "s1")}


def test_search_logs_report_what_was_recorded(admin, history):
    page = admin.get(f"{LOGS}/searches").json()

    assert page["total"] == 4
    assert [(item["query"], item["results"], item["similarity"]) for item in page["items"]] == [
        ("silla 100%", 3, 81), ("olla", 0, None), ("mesa", None, None), ("silla", 3, 81)]
    assert page["items"][0]["company"] == "Shop CO"


@pytest.mark.parametrize("params, queries", [
    ({"has_results": "false"}, ["olla"]),
    ({"has_results": "true"}, ["silla 100%", "silla"]),
    ({"search": "SILLA", "user_id": OTHER_ID}, ["silla"]),
    ({"search": "0%"}, ["silla 100%"]),
    ({"search": "_"}, []),
    ({"search": "   "}, ["silla 100%", "olla", "mesa", "silla"]),
])
def test_search_logs_filters(admin, history, params, queries):
    assert [item["query"] for item in admin.get(f"{LOGS}/searches", params=params).json()["items"]] == queries


@pytest.mark.parametrize("search", ["audifonos", "AUDÍFONOS", "ninos"])
def test_search_ignores_accents_and_case(admin, db, search):
    db.add(_search(1, "Audífonos para niños"))
    db.commit()

    assert admin.get(f"{LOGS}/searches", params={"search": search}).json()["total"] == 1


@pytest.mark.parametrize("log", ["chats", "messages", "searches"])
def test_pages_cover_every_row_once(admin, history, log):
    everything = admin.get(f"{LOGS}/{log}", params={"range": "all"}).json()
    paged = []
    for number in range(1, everything["total"] + 1):
        page = admin.get(f"{LOGS}/{log}", params={"range": "all", "page": number, "page_size": 1}).json()
        assert page["total"] == everything["total"]
        paged += page["items"]

    assert paged == everything["items"]
    assert admin.get(f"{LOGS}/{log}", params={"page": 999}).json()["items"] == []


@pytest.mark.parametrize("log", ["chats", "messages", "searches"])
def test_logs_without_data(admin, log):
    assert admin.get(f"{LOGS}/{log}").json() == {"total": 0, "latest_at": None, "items": []}


@pytest.mark.parametrize("params", [
    {"page": 0}, {"page_size": 0}, {"page_size": 5000}, {"range": "1y"}, {"search": "x" * 201}])
def test_invalid_log_parameters_are_rejected(admin, params):
    assert admin.get(f"{LOGS}/searches", params=params).status_code == 422


@pytest.mark.parametrize("log", ["chats", "messages", "searches"])
def test_only_admins_read_the_logs(tenant, new_client, log):
    assert tenant.get(f"{LOGS}/{log}").status_code == 403
    assert new_client().get(f"{LOGS}/{log}").status_code == 401

from datetime import datetime, timedelta, timezone

import pytest

from models.schema import ChatHistory, ProductClick, ProductEmbedding, ProductSyncVersion, SearchHistory

METRICS = "/api/v1/admin/metrics"
OVERVIEW = "/api/v1/admin/overview"
NOW = datetime.now(timezone.utc)
TENANT_ID = 2


def _chat(when, tokens=1000, latency=3000, session="s1", question="tienen audifonos?"):
    return [
        ChatHistory(user_id=TENANT_ID, session_id=session, role="user", message=question, tokens_used=0,
                    latency_ms=0, created_at=when),
        ChatHistory(user_id=TENANT_ID, session_id=session, role="assistant", message="Sí", tokens_used=tokens,
                    latency_ms=latency, created_at=when),
    ]


def _search(when, query="audifonos", results=3, score=0.8, latency=40):
    return SearchHistory(user_id=TENANT_ID, query_text=query, results_count=results, top_score=score,
                         latency_ms=latency, created_at=when)


def _click(when, variant_id=1, name="Lampara", source="search", user_id=TENANT_ID):
    return ProductClick(user_id=user_id, company_id="1", variant_id=variant_id, product_name=name, source=source,
                        created_at=when)


@pytest.fixture
def usage(db):
    db.add_all([
        *_chat(NOW - timedelta(seconds=30)),
        *_chat(NOW - timedelta(seconds=20), tokens=500, latency=1000),
        *_chat(NOW - timedelta(days=9), tokens=200, session="s2"),
        _search(NOW - timedelta(seconds=30)),
        _search(NOW - timedelta(seconds=20), query=" Audifonos ", score=0.6),
        _search(NOW - timedelta(seconds=10), query="olla magica", results=0, score=None),
        _search(NOW - timedelta(seconds=10), query="  ", results=0, score=None),
        _search(NOW - timedelta(days=9), query="lampara", results=None, score=None, latency=None),
        _click(NOW - timedelta(seconds=30)),
        _click(NOW - timedelta(seconds=20), name="Lampara LED", source="chat"),
        _click(NOW - timedelta(seconds=10), variant_id=2, name="Olla"),
        _click(NOW - timedelta(days=9)),
    ])
    db.commit()


def test_tokens_and_latency_come_from_the_assistant_answers(admin, usage):
    metrics = admin.get(METRICS).json()

    assert metrics["totals"]["chats"] == 2
    assert metrics["totals"]["conversations"] == 1
    assert metrics["totals"]["tokens"] == 1500
    assert metrics["totals"]["avg_chat_latency_ms"] == 2000
    assert metrics["tenant_activity"] == [
        {"email": "tenant@shop.com", "chats": 2, "searches": 4, "clicks": 3, "tokens": 1500}]


def test_search_success_rate_uses_the_recorded_results(admin, usage):
    totals = admin.get(METRICS).json()["totals"]

    assert (totals["searches"], totals["searches_without_results"]) == (4, 2)
    assert totals["search_success_rate"] == 50.0
    assert totals["avg_search_latency_ms"] == 40


def test_clicks_show_where_they_come_from_and_the_products_with_most_visits(admin, usage):
    metrics = admin.get(METRICS).json()

    totals = metrics["totals"]
    assert (totals["clicks"], totals["clicks_from_search"], totals["clicks_from_chat"]) == (3, 2, 1)
    assert metrics["previous_totals"]["clicks"] == 1
    assert metrics["top_products"] == [
        {"variant_id": 1, "name": "Lampara LED", "clicks": 2}, {"variant_id": 2, "name": "Olla", "clicks": 1}]


def test_same_product_id_of_two_tenants_is_not_mixed(admin, db):
    db.add_all([_click(NOW, name="Olla"), _click(NOW, name="Mesa", user_id=1)])
    db.commit()

    metrics = admin.get(METRICS, params={"range": "all"}).json()

    assert [(row["name"], row["clicks"]) for row in metrics["top_products"]] == [("Mesa", 1), ("Olla", 1)]
    assert [(row["email"], row["clicks"]) for row in metrics["tenant_activity"]] == [
        ("admin@rag.com", 1), ("tenant@shop.com", 1)]


def test_previous_period_is_reported_for_comparison(admin, usage):
    previous = admin.get(METRICS, params={"range": "7d"}).json()["previous_totals"]

    assert (previous["chats"], previous["tokens"], previous["searches"]) == (1, 200, 1)
    assert previous["search_success_rate"] is None


def test_top_queries_are_grouped_and_measured(admin, usage):
    metrics = admin.get(METRICS).json()

    assert metrics["top_queries"] == [
        {"query": "audifonos", "hits": 2, "similarity": 70},
        {"query": "olla magica", "hits": 1, "similarity": None},
    ]
    assert metrics["queries_without_results"] == [{"query": "olla magica", "hits": 1, "similarity": None}]


@pytest.mark.parametrize("time_range, bucket, points", [
    ("24h", "hour", 24), ("7d", "day", 7), ("30d", "day", 30), ("90d", "day", 90), ("all", "day", 10),
])
@pytest.mark.parametrize("utc_offset", [0, -300, 330])
def test_timeline_covers_the_range_and_adds_up_to_the_totals(admin, usage, time_range, bucket, points, utc_offset):
    metrics = admin.get(METRICS, params={"range": time_range, "utc_offset": utc_offset}).json()
    timeline, totals = metrics["timeline"], metrics["totals"]

    assert metrics["bucket"] == bucket
    assert abs(len(timeline) - points) <= (time_range == "all")
    for key in ("chats", "searches", "searches_without_results", "clicks"):
        assert sum(point[key] for point in timeline) == totals[key]


def test_days_start_at_local_midnight(admin, db):
    local_zone = timezone(timedelta(hours=-5))
    midnight = datetime.now(local_zone).replace(
        hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    db.add_all([_search(midnight - timedelta(seconds=1)), _search(midnight)])
    db.commit()

    timeline = admin.get(METRICS, params={"utc_offset": -300}).json()["timeline"]

    assert datetime.fromisoformat(timeline[-1]["start"]) == midnight
    assert [point["searches"] for point in timeline[-2:]] == [1, 1]


def test_long_history_is_grouped_by_week_without_comparison(admin, db):
    db.add(_search(NOW - timedelta(days=200)))
    db.commit()

    metrics = admin.get(METRICS, params={"range": "all"}).json()

    assert metrics["bucket"] == "week"
    assert metrics["previous_totals"] is None
    assert metrics["timeline"][0]["searches"] == 1


@pytest.mark.parametrize("time_range", ["24h", "7d", "all"])
def test_metrics_without_data(admin, time_range):
    metrics = admin.get(METRICS, params={"range": time_range}).json()

    assert metrics["totals"]["tokens"] == 0
    assert metrics["totals"]["search_success_rate"] is None
    assert metrics["totals"]["avg_chat_latency_ms"] is None
    assert metrics["top_queries"] == []
    assert metrics["tenant_activity"][0]["searches"] == 0


@pytest.mark.parametrize("params", [{"range": "1y"}, {"utc_offset": 5000}])
def test_invalid_metrics_parameters_are_rejected(admin, params):
    assert admin.get(METRICS, params=params).status_code == 422


def test_overview_counts_only_what_is_active(admin, db):
    db.add(ProductEmbedding(variant_id=1, user_id=TENANT_ID))
    db.commit()

    before = admin.get(OVERVIEW).json()
    admin.delete(f"/api/v1/admin/users/{TENANT_ID}")
    after = admin.get(OVERVIEW).json()

    before.pop("recent_activity")
    after.pop("recent_activity")
    assert before == {"active_users": 2, "total_users": 2, "connected_companies": 2, "indexed_products": 1,
                      "active_api_keys": 1}
    assert after == {"active_users": 1, "total_users": 2, "connected_companies": 0, "indexed_products": 1,
                     "active_api_keys": 0}


def test_recent_activity_mixes_sources_and_is_sorted(admin, db):
    db.add_all([
        *_chat(NOW - timedelta(minutes=3), question="hola"),
        _search(NOW - timedelta(minutes=1), query="cama"),
        ProductSyncVersion(user_id=TENANT_ID, variant_id=1, source_ts=1, updated_at=NOW - timedelta(minutes=2)),
        ProductSyncVersion(user_id=TENANT_ID, variant_id=2, source_ts=1, updated_at=NOW - timedelta(days=1)),
    ])
    db.commit()

    activity = admin.get(OVERVIEW).json()["recent_activity"]

    assert [(entry["type"], entry["detail"]) for entry in activity] == [
        ("search", "cama"), ("sync", None), ("chat", "hola")]
    assert {entry["email"] for entry in activity} == {"tenant@shop.com"}


def test_recent_activity_is_limited(admin, db):
    db.add_all([_search(NOW - timedelta(minutes=minute)) for minute in range(20)])
    db.commit()

    assert len(admin.get(OVERVIEW).json()["recent_activity"]) == 8


def test_tenant_cannot_read_system_analytics(tenant):
    assert tenant.get(METRICS).status_code == 403
    assert tenant.get(OVERVIEW).status_code == 403

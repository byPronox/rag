METRICS = "/api/v1/user/dashboard-metrics/1"


def test_metrics_of_the_selected_company_and_period(tenant, store):
    metrics = tenant.get(METRICS, params={"range": "7d"}).json()

    totals = metrics["totals"]
    assert (totals["chats"], totals["conversations"], totals["tokens"]) == (2, 1, 200)
    assert (totals["searches"], totals["searches_without_results"], totals["search_success_rate"]) == (2, 1, 50.0)
    assert metrics["catalog"]["products"] == 3
    assert sum(point["searches"] for point in metrics["timeline"]) == 2
    assert [row["query"] for row in metrics["queries_without_results"]] == ["olla"]
    assert totals["clicks"] == 1
    assert metrics["top_products"] == [{"variant_id": 1, "name": "Lámpara de pie", "clicks": 1}]


def test_recent_activity_shows_only_what_happened(tenant, store):
    activity = tenant.get(METRICS).json()["recent_activity"]

    assert [(entry["type"], entry["detail"]) for entry in activity] == [
        ("search", "lampara"), ("search", "olla"), ("chat", "¿Y sillas?"), ("chat", "¿Tienen lámparas?"),
        ("chat", "hola")]


def test_all_time_starts_with_the_first_record_of_the_company(tenant, store):
    metrics = tenant.get(METRICS, params={"range": "all"}).json()

    assert metrics["totals"]["chats"] == 3
    assert metrics["previous_totals"] is None
    assert len(metrics["timeline"]) == 51


def test_company_without_activity(tenant):
    metrics = tenant.get(METRICS).json()

    assert metrics["catalog"] == {"products": 0, "indexed": 0, "enriched": 0, "out_of_stock": 0, "last_sync_at": None}
    assert metrics["totals"]["search_success_rate"] is None
    assert metrics["recent_activity"] == []

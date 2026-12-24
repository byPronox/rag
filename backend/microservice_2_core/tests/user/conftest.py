from datetime import datetime, timedelta, timezone

import pytest

from models.schema import (
    ChatHistory, ProductClick, ProductEmbedding, ProductSyncVersion, SearchHistory, User, UserCompany,
)

NOW = datetime.now(timezone.utc)
SYNCED_AT = NOW - timedelta(hours=2)


def _product(variant_id, name, company_id, user_id=2, stock=5, **values):
    return ProductEmbedding(
        variant_id=variant_id, user_id=user_id, company_id=company_id, display_name=name, stock=stock,
        price_included=11.2, currency="USD", **values)


def _chat(session, question, answer, minutes_ago, user_id=2, company_id="1"):
    common = {"session_id": session, "user_id": user_id, "company_id": company_id,
              "created_at": NOW - timedelta(minutes=minutes_ago)}
    return [
        ChatHistory(role="user", message=question, tokens_used=0, latency_ms=0, **common),
        ChatHistory(role="assistant", message=answer, tokens_used=100, latency_ms=900, **common),
    ]


def _search(query, minutes_ago, results=2, user_id=2, company_id="1"):
    return SearchHistory(
        user_id=user_id, company_id=company_id, query_text=query, results_count=results,
        top_score=0.8 if results else None, latency_ms=40, created_at=NOW - timedelta(minutes=minutes_ago))


def _click(name, variant_id, user_id=2, company_id="1"):
    return ProductClick(user_id=user_id, company_id=company_id, variant_id=variant_id, product_name=name,
                        source="chat", created_at=NOW - timedelta(minutes=1))


@pytest.fixture
def store(db):
    db.add_all([
        User(id=3, email="other@shop.com", hashed_password="x", role="user"),
        UserCompany(user_id=3, platform_company_id="9", company_name="Secret Store"),
        UserCompany(user_id=3, platform_company_id="1", company_name="Same Id Store"),
        UserCompany(user_id=2, platform_company_id="7", company_name="Closed", is_active=False),
        _product(1, "Lámpara de pie", "1", sku="LAM-1", category="Iluminación", embedding=[0.1] * 384,
                 search_keywords=["foco"]),
        _product(2, "Silla", "1", stock=0),
        _product(3, "Tarjeta de regalo", "global", embedding=[0.1] * 384),
        _product(4, "Mesa CO", "2"),
        _product(5, "Secret product", "1", user_id=3),
        ProductSyncVersion(user_id=2, variant_id=1, source_ts=1, updated_at=SYNCED_AT),
        ProductSyncVersion(user_id=3, variant_id=1, source_ts=1, updated_at=NOW),
    ])
    for messages in (
        _chat("s1", "¿Tienen lámparas?", "Sí, la de pie", 10),
        _chat("s1", "¿Y sillas?", "Una", 5),
        _chat("s2", "hola", "¡Hola!", 50 * 24 * 60),
        _chat("s1", "pregunta de CO", "Mesa CO", 3, company_id="2"),
        _chat("s1", "secret question", "secret answer", 1, user_id=3),
    ):
        db.add_all(messages)
        db.commit()
    db.add_all([
        _search("lampara", 1),
        _search("olla", 2, results=0),
        _search("mesa", 3, company_id="2"),
        _search("secret query", 1, user_id=3),
        _click("Lámpara de pie", 1),
        _click("Mesa CO", 4, company_id="2"),
        _click("Secret product", 5, user_id=3),
    ])
    db.commit()
    return db

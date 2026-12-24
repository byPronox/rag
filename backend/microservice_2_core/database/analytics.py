from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import ceil

from sqlalchemy import Numeric, cast, distinct, extract, func
from sqlalchemy.orm import Session

from database.queries import EVERYONE, Scope
from models.schema import (
    ChatHistory,
    ProductClick,
    ProductEmbedding,
    ProductSyncVersion,
    SearchHistory,
    User,
    UserCompany,
    UserConfig,
)

HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
WEEK = timedelta(days=7)
BUCKET_NAMES = {HOUR: "hour", DAY: "day", WEEK: "week"}
RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90}
MAX_DAILY_BUCKETS = 90
TOP_RESULTS = 5
RECENT_ACTIVITY_LIMIT = 8

IS_QUESTION = ChatHistory.role == "user"
IS_ANSWER = ChatHistory.role == "assistant"


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime
    bucket: timedelta

    def previous(self) -> "Period":
        return Period(self.start - (self.end - self.start), self.start, self.bucket)

    def contains(self, column) -> tuple:
        return column >= self.start, column < self.end


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _first_record_at(db: Session, scope: Scope) -> datetime | None:
    dates = [
        db.query(func.min(table.created_at)).filter(*scope.of(table)).scalar()
        for table in (ChatHistory, SearchHistory, ProductClick)
    ]
    return min((_as_utc(date) for date in dates if date), default=None)


def build_period(db: Session, time_range: str, utc_offset: int, scope: Scope = EVERYONE) -> Period:
    now = datetime.now(timezone.utc)
    local_zone = timezone(timedelta(minutes=utc_offset))
    local_now = now.astimezone(local_zone)

    if time_range == "24h":
        start = local_now.replace(minute=0, second=0, microsecond=0) - 23 * HOUR
        return Period(start.astimezone(timezone.utc), now, HOUR)

    if time_range == "all":
        first_day = (_first_record_at(db, scope) or now).astimezone(local_zone)
    else:
        first_day = local_now - (RANGE_DAYS[time_range] - 1) * DAY
    start = first_day.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return Period(start, now, DAY if now - start <= MAX_DAILY_BUCKETS * DAY else WEEK)


def _to_int(value) -> int | None:
    return None if value is None else round(value)


def usage_totals(db: Session, period: Period, scope: Scope) -> dict:
    chats, conversations, tokens, chat_latency = db.query(
        func.count(ChatHistory.id).filter(IS_QUESTION),
        func.count(distinct(ChatHistory.session_id)).filter(IS_QUESTION),
        func.coalesce(func.sum(ChatHistory.tokens_used), 0),
        func.avg(ChatHistory.latency_ms).filter(IS_ANSWER, ChatHistory.latency_ms > 0),
    ).filter(*period.contains(ChatHistory.created_at), *scope.of(ChatHistory)).one()

    searches, measured, without_results, search_latency = db.query(
        func.count(SearchHistory.id),
        func.count(SearchHistory.results_count),
        func.count(SearchHistory.id).filter(SearchHistory.results_count == 0),
        func.avg(SearchHistory.latency_ms),
    ).filter(*period.contains(SearchHistory.created_at), *scope.of(SearchHistory)).one()

    clicks, from_search, from_chat = db.query(
        func.count(ProductClick.id),
        func.count(ProductClick.id).filter(ProductClick.source == "search"),
        func.count(ProductClick.id).filter(ProductClick.source == "chat"),
    ).filter(*period.contains(ProductClick.created_at), *scope.of(ProductClick)).one()

    return {
        "chats": chats,
        "conversations": conversations,
        "tokens": tokens,
        "avg_chat_latency_ms": _to_int(chat_latency),
        "searches": searches,
        "searches_without_results": without_results,
        "search_success_rate": round(100 * (measured - without_results) / measured, 1) if measured else None,
        "avg_search_latency_ms": _to_int(search_latency),
        "clicks": clicks,
        "clicks_from_search": from_search,
        "clicks_from_chat": from_chat,
    }


def _count_by_bucket(db: Session, period: Period, scope: Scope, table, *columns) -> dict[int, tuple]:
    seconds_since_start = cast(extract("epoch", table.created_at), Numeric) - int(period.start.timestamp())
    bucket = func.floor(seconds_since_start / int(period.bucket.total_seconds())).label("bucket")
    rows = db.query(bucket, *columns).filter(
        *period.contains(table.created_at), *scope.of(table)).group_by("bucket").all()
    return {int(row[0]): tuple(row[1:]) for row in rows}


def usage_timeline(db: Session, period: Period, scope: Scope) -> list[dict]:
    chats = _count_by_bucket(db, period, scope, ChatHistory, func.count(ChatHistory.id).filter(IS_QUESTION))
    searches = _count_by_bucket(
        db, period, scope, SearchHistory,
        func.count(SearchHistory.id),
        func.count(SearchHistory.id).filter(SearchHistory.results_count == 0),
    )
    clicks = _count_by_bucket(db, period, scope, ProductClick, func.count(ProductClick.id))
    timeline = []
    for index in range(ceil((period.end - period.start) / period.bucket)):
        total, without_results = searches.get(index, (0, 0))
        timeline.append({
            "start": period.start + index * period.bucket,
            "chats": chats.get(index, (0,))[0],
            "searches": total,
            "searches_without_results": without_results,
            "clicks": clicks.get(index, (0,))[0],
        })
    return timeline


def top_queries(db: Session, period: Period, scope: Scope, only_without_results: bool = False) -> list[dict]:
    query_text = func.lower(func.trim(SearchHistory.query_text)).label("query")
    hits = func.count(SearchHistory.id).label("hits")
    rows = db.query(query_text, hits, func.avg(SearchHistory.top_score)).filter(
        *period.contains(SearchHistory.created_at),
        *scope.of(SearchHistory),
        func.trim(SearchHistory.query_text) != "",
    )
    if only_without_results:
        rows = rows.filter(SearchHistory.results_count == 0)
    return [
        {"query": query, "hits": count, "similarity": None if score is None else round(100 * float(score))}
        for query, count, score in rows.group_by("query").order_by(hits.desc(), "query").limit(TOP_RESULTS)
    ]


def top_products(db: Session, period: Period, scope: Scope) -> list[dict]:
    clicks = func.count(ProductClick.id).label("clicks")
    rows = db.query(ProductClick.variant_id, func.max(ProductClick.product_name).label("name"), clicks).filter(
        *period.contains(ProductClick.created_at), *scope.of(ProductClick),
    ).group_by(ProductClick.user_id, ProductClick.variant_id).order_by(clicks.desc(), "name").limit(TOP_RESULTS)
    return [row._asdict() for row in rows]


def usage_report(db: Session, time_range: str, utc_offset: int, scope: Scope = EVERYONE) -> dict:
    period = build_period(db, time_range, utc_offset, scope)
    return {
        "range": time_range,
        "bucket": BUCKET_NAMES[period.bucket],
        "totals": usage_totals(db, period, scope),
        "previous_totals": None if time_range == "all" else usage_totals(db, period.previous(), scope),
        "timeline": usage_timeline(db, period, scope),
        "top_queries": top_queries(db, period, scope),
        "queries_without_results": top_queries(db, period, scope, only_without_results=True),
        "top_products": top_products(db, period, scope),
    }


def _count_by_tenant(db: Session, period: Period, table) -> dict[int, int]:
    return dict(db.query(table.user_id, func.count(table.id)).filter(
        *period.contains(table.created_at)).group_by(table.user_id).all())


def tenant_activity(db: Session, period: Period) -> list[dict]:
    chats = {row.user_id: row for row in db.query(
        ChatHistory.user_id,
        func.count(ChatHistory.id).filter(IS_QUESTION).label("total"),
        func.coalesce(func.sum(ChatHistory.tokens_used), 0).label("tokens"),
    ).filter(*period.contains(ChatHistory.created_at)).group_by(ChatHistory.user_id)}
    searches = _count_by_tenant(db, period, SearchHistory)
    clicks = _count_by_tenant(db, period, ProductClick)

    activity = [
        {
            "email": email,
            "chats": chats[user_id].total if user_id in chats else 0,
            "searches": searches.get(user_id, 0),
            "clicks": clicks.get(user_id, 0),
            "tokens": chats[user_id].tokens if user_id in chats else 0,
        }
        for user_id, email, role in db.query(User.id, User.email, User.role).order_by(User.email)
        if role == "user" or user_id in chats or user_id in searches or user_id in clicks
    ]
    return sorted(activity, key=lambda row: row["chats"] + row["searches"], reverse=True)


def platform_totals(db: Session) -> dict:
    return {
        "active_users": db.query(User).filter(User.is_active.is_(True)).count(),
        "total_users": db.query(User).count(),
        "connected_companies": db.query(UserCompany).filter(UserCompany.is_active.is_(True)).count(),
        "indexed_products": db.query(ProductEmbedding.variant_id).count(),
        "active_api_keys": db.query(UserConfig.id).join(User).filter(
            User.is_active.is_(True), UserConfig.is_active.is_(True), UserConfig.system_api_key.isnot(None)).count(),
    }


def _last_questions(db: Session, scope: Scope) -> list[dict]:
    chats = db.query(User.email, ChatHistory.message, ChatHistory.created_at).join(
        User, User.id == ChatHistory.user_id).filter(IS_QUESTION, *scope.of(ChatHistory)).order_by(
        ChatHistory.created_at.desc()).limit(RECENT_ACTIVITY_LIMIT)
    return [{"type": "chat", "email": email, "detail": message, "at": _as_utc(at)} for email, message, at in chats]


def _last_searches(db: Session, scope: Scope) -> list[dict]:
    searches = db.query(User.email, SearchHistory.query_text, SearchHistory.created_at).join(
        User, User.id == SearchHistory.user_id).filter(*scope.of(SearchHistory)).order_by(
        SearchHistory.created_at.desc()).limit(RECENT_ACTIVITY_LIMIT)
    return [{"type": "search", "email": email, "detail": query, "at": _as_utc(at)} for email, query, at in searches]


def _last_syncs(db: Session) -> list[dict]:
    last_sync = func.max(ProductSyncVersion.updated_at)
    syncs = db.query(User.email, last_sync).join(
        User, User.id == ProductSyncVersion.user_id).group_by(User.email).order_by(
        last_sync.desc()).limit(RECENT_ACTIVITY_LIMIT)
    return [{"type": "sync", "email": email, "detail": None, "at": _as_utc(at)} for email, at in syncs]


def _newest(entries: list[dict]) -> list[dict]:
    return sorted(entries, key=lambda entry: entry["at"], reverse=True)[:RECENT_ACTIVITY_LIMIT]


def recent_activity(db: Session) -> list[dict]:
    return _newest([*_last_questions(db, EVERYONE), *_last_searches(db, EVERYONE), *_last_syncs(db)])


def company_activity(db: Session, scope: Scope) -> list[dict]:
    return _newest([*_last_questions(db, scope), *_last_searches(db, scope)])

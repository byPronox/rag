from dataclasses import dataclass

from sqlalchemy import case, func, select, tuple_
from sqlalchemy.orm import Query, Session

from database.analytics import Period
from models.schema import ChatHistory, SearchHistory, User, UserCompany

ACCENTED = "ÁÉÍÓÚÜÑáéíóúüñ"
UNACCENTED = "AEIOUUNaeiouun"
REMOVE_ACCENTS = str.maketrans(ACCENTED, UNACCENTED)


@dataclass(frozen=True)
class LogFilters:
    period: Period
    user_id: int | None = None
    search: str | None = None

    def conditions(self, table, text_column) -> list:
        conditions = [*self.period.contains(table.created_at)]
        if self.user_id is not None:
            conditions.append(table.user_id == self.user_id)
        if self.search:
            plain_text = func.translate(text_column, ACCENTED, UNACCENTED)
            conditions.append(plain_text.icontains(self.search.translate(REMOVE_ACCENTS), autoescape=True))
        return conditions


@dataclass(frozen=True)
class Page:
    number: int
    size: int

    def of(self, query: Query) -> list:
        return query.limit(self.size).offset((self.number - 1) * self.size).all()


def _company_names(db: Session, user_ids: set[int]) -> dict[tuple[int, str], str]:
    companies = db.query(UserCompany).filter(UserCompany.user_id.in_(user_ids))
    return {(company.user_id, company.platform_company_id): company.company_name for company in companies}


def _in_matching_sessions(filters: LogFilters):
    matching_sessions = select(ChatHistory.user_id, ChatHistory.session_id).where(
        *filters.conditions(ChatHistory, ChatHistory.message))
    return tuple_(ChatHistory.user_id, ChatHistory.session_id).in_(matching_sessions)


def chat_sessions(db: Session, filters: LogFilters, page: Page) -> dict:
    last_at = func.max(ChatHistory.created_at).label("last_at")
    sessions = db.query(
        ChatHistory.user_id,
        ChatHistory.session_id,
        User.email,
        func.max(ChatHistory.company_id).label("company_id"),
        func.count(ChatHistory.id).label("messages"),
        func.coalesce(func.sum(ChatHistory.tokens_used), 0).label("tokens"),
        func.max(case((ChatHistory.role == "user", ChatHistory.id))).label("last_question_id"),
        last_at,
    ).join(User, User.id == ChatHistory.user_id).filter(_in_matching_sessions(filters)).group_by(
        ChatHistory.user_id, ChatHistory.session_id, User.email)

    summary = sessions.subquery()
    total, latest_at = db.query(func.count(), func.max(summary.c.last_at)).select_from(summary).one()
    rows = page.of(sessions.order_by(last_at.desc(), ChatHistory.session_id))
    questions = dict(db.query(ChatHistory.id, ChatHistory.message).filter(
        ChatHistory.id.in_([row.last_question_id for row in rows])).all())
    companies = _company_names(db, {row.user_id for row in rows})

    return {
        "total": total,
        "latest_at": latest_at,
        "items": [
            {
                "session_id": row.session_id,
                "user_id": row.user_id,
                "email": row.email,
                "company": companies.get((row.user_id, row.company_id)),
                "last_question": questions.get(row.last_question_id),
                "messages": row.messages,
                "tokens": row.tokens,
                "last_at": row.last_at,
            }
            for row in rows
        ],
    }


def chat_messages(db: Session, filters: LogFilters, page: Page, session_id: str | None = None) -> dict:
    messages = db.query(ChatHistory, User.email).join(User, User.id == ChatHistory.user_id).filter(
        _in_matching_sessions(filters))
    if session_id is not None:
        messages = messages.filter(ChatHistory.session_id == session_id)

    total, latest_at = messages.with_entities(func.count(ChatHistory.id), func.max(ChatHistory.created_at)).one()
    rows = page.of(messages.order_by(ChatHistory.created_at, ChatHistory.id))
    companies = _company_names(db, {message.user_id for message, _ in rows})

    return {
        "total": total,
        "latest_at": latest_at,
        "items": [
            {
                "id": message.id,
                "session_id": message.session_id,
                "email": email,
                "company": companies.get((message.user_id, message.company_id)),
                "role": message.role,
                "message": message.message,
                "tokens": message.tokens_used,
                "latency_ms": message.latency_ms,
                "created_at": message.created_at,
            }
            for message, email in rows
        ],
    }


def searches(db: Session, filters: LogFilters, page: Page, has_results: bool | None = None) -> dict:
    query = db.query(SearchHistory, User.email).join(User, User.id == SearchHistory.user_id).filter(
        *filters.conditions(SearchHistory, SearchHistory.query_text))
    if has_results is not None:
        query = query.filter(SearchHistory.results_count > 0 if has_results else SearchHistory.results_count == 0)

    total, latest_at = query.with_entities(func.count(SearchHistory.id), func.max(SearchHistory.created_at)).one()
    rows = page.of(query.order_by(SearchHistory.created_at.desc(), SearchHistory.id.desc()))
    companies = _company_names(db, {search.user_id for search, _ in rows})

    return {
        "total": total,
        "latest_at": latest_at,
        "items": [
            {
                "id": search.id,
                "email": email,
                "company": companies.get((search.user_id, search.company_id)),
                "query": search.query_text,
                "results": search.results_count,
                "similarity": None if search.top_score is None else round(100 * float(search.top_score)),
                "latency_ms": search.latency_ms,
                "created_at": search.created_at,
            }
            for search, email in rows
        ],
    }

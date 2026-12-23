from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Query

ACCENTED = "ÁÉÍÓÚÜÑáéíóúüñ"
UNACCENTED = "AEIOUUNaeiouun"
REMOVE_ACCENTS = str.maketrans(ACCENTED, UNACCENTED)


def contains_text(column, text: str):
    return func.translate(column, ACCENTED, UNACCENTED).icontains(text.translate(REMOVE_ACCENTS), autoescape=True)


@dataclass(frozen=True)
class Scope:
    user_id: int | None = None
    company_id: str | None = None

    def of(self, table) -> list:
        conditions = []
        if self.user_id is not None:
            conditions.append(table.user_id == self.user_id)
        if self.company_id is not None:
            conditions.append(table.company_id == self.company_id)
        return conditions


EVERYONE = Scope()


@dataclass(frozen=True)
class Page:
    number: int
    size: int

    def of(self, query: Query) -> list:
        return query.limit(self.size).offset((self.number - 1) * self.size).all()

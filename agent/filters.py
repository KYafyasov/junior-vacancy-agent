"""Дедупликация и детерминированный пре-фильтр.

Цель: дёшево и предсказуемо отсеять явно нерелевантные вакансии до LLM,
чтобы не тратить на них токены. Все решения здесь — по жёстким правилам,
без LLM. LLM подключается только на оставшемся пуле.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from agent.models import Criteria, RejectedVacancy, Vacancy

log = logging.getLogger(__name__)


def deduplicate(vacancies: list[Vacancy]) -> tuple[list[Vacancy], list[Vacancy]]:
    """Убрать дубли по URL и по (title + company). Сохраняем первое вхождение."""
    seen_urls: set[str] = set()
    seen_title_company: set[str] = set()
    unique: list[Vacancy] = []
    duplicates: list[Vacancy] = []

    for v in vacancies:
        url_key = v.dedup_key_url
        tc_key = v.dedup_key_title_company
        if url_key in seen_urls or tc_key in seen_title_company:
            duplicates.append(v)
            continue
        seen_urls.add(url_key)
        seen_title_company.add(tc_key)
        unique.append(v)

    log.info("Дедуп: %d уникальных, %d дублей", len(unique), len(duplicates))
    return unique, duplicates


def prefilter(
    vacancies: list[Vacancy],
    criteria: Criteria,
    *,
    today: date | None = None,
) -> tuple[list[Vacancy], list[RejectedVacancy]]:
    """Грубый детерминированный фильтр. Возвращает (прошедшие, отсеянные с причинами)."""
    today = today or date.today()
    cutoff = today - timedelta(days=criteria.max_age_days)

    passed: list[Vacancy] = []
    rejected: list[RejectedVacancy] = []

    for v in vacancies:
        reason = _reject_reason(v, criteria, cutoff)
        if reason:
            rejected.append(RejectedVacancy(vacancy=v, reason=reason))
        else:
            passed.append(v)

    log.info("Пре-фильтр: %d прошли, %d отсеяны", len(passed), len(rejected))
    return passed, rejected


def _reject_reason(v: Vacancy, criteria: Criteria, cutoff: date) -> str | None:
    """Вернуть причину отсева или None, если вакансия проходит."""
    if v.published_at < cutoff:
        return f"старая вакансия: опубликована {v.published_at}, граница {cutoff}"

    if not _matches_grade(v, criteria.target_grades):
        return f"грейд не подходит: experience='{v.experience}', title='{v.title}'"

    if not _matches_location(v, criteria.locations_allowed):
        return f"локация не подходит: '{v.location}'"

    return None


_GRADE_HINTS = {
    "intern": ("intern", "стажёр", "стажер", "стажировка"),
    "junior": ("junior", "джун", "младший"),
}


def _matches_grade(v: Vacancy, target_grades: list[str]) -> bool:
    """Грейд матчится либо по полю experience, либо по словам в title."""
    if v.experience in target_grades:
        return True
    title_lower = v.title.lower()
    for grade in target_grades:
        for hint in _GRADE_HINTS.get(grade, ()):
            if hint in title_lower:
                return True
    return False


def _matches_location(v: Vacancy, allowed: list[str]) -> bool:
    loc_lower = v.location.lower()
    return any(token in loc_lower for token in allowed)

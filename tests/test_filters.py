"""Тесты дедупликации и пре-фильтра."""

from __future__ import annotations

from datetime import date

import pytest

from agent.filters import deduplicate, prefilter
from agent.models import Criteria, Vacancy


def _v(**overrides) -> Vacancy:
    base = {
        "id": "x",
        "title": "Junior Аналитик",
        "company": "TestCo",
        "location": "Москва",
        "employment": "full-time",
        "experience": "junior",
        "salary": None,
        "published_at": "2026-04-20",
        "url": "https://example.com/v/x",
        "description": "",
        "requirements": "",
    }
    base.update(overrides)
    return Vacancy(**base)


@pytest.fixture
def criteria() -> Criteria:
    return Criteria(raw_text="test")


# --- Дедуп ---

def test_dedup_by_url() -> None:
    a = _v(id="1", url="https://example.com/v/1")
    b = _v(id="2", url="https://example.com/v/1", title="Other")
    unique, dups = deduplicate([a, b])
    assert len(unique) == 1
    assert unique[0].id == "1"
    assert len(dups) == 1


def test_dedup_by_url_normalizes_trailing_slash_and_case() -> None:
    a = _v(id="1", url="https://Example.com/v/1")
    b = _v(id="2", url="https://example.com/v/1/")
    unique, _ = deduplicate([a, b])
    assert len(unique) == 1


def test_dedup_by_title_and_company() -> None:
    a = _v(id="1", title="Junior Analyst", company="Ozon", url="https://example.com/v/1")
    b = _v(id="2", title="junior analyst", company="ozon", url="https://example.com/v/2")
    unique, dups = deduplicate([a, b])
    assert len(unique) == 1
    assert len(dups) == 1


def test_dedup_keeps_distinct() -> None:
    a = _v(id="1", title="Junior A", company="X", url="https://example.com/v/1")
    b = _v(id="2", title="Junior B", company="Y", url="https://example.com/v/2")
    unique, dups = deduplicate([a, b])
    assert len(unique) == 2
    assert dups == []


def test_dedup_empty() -> None:
    assert deduplicate([]) == ([], [])


# --- Пре-фильтр: дата ---

def test_prefilter_rejects_old_vacancy(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(published_at="2025-12-01")
    passed, rejected = prefilter([v], criteria, today=today)
    assert passed == []
    assert "старая" in rejected[0].reason


def test_prefilter_keeps_recent(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(published_at="2026-04-01")
    passed, _ = prefilter([v], criteria, today=today)
    assert len(passed) == 1


# --- Пре-фильтр: грейд ---

def test_prefilter_rejects_senior(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(experience="senior", title="Senior Engineer")
    passed, rejected = prefilter([v], criteria, today=today)
    assert passed == []
    assert "грейд" in rejected[0].reason


def test_prefilter_keeps_intern_by_field(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(experience="intern", title="Стажёр")
    passed, _ = prefilter([v], criteria, today=today)
    assert len(passed) == 1


def test_prefilter_keeps_intern_by_title_word(criteria: Criteria) -> None:
    """Если поле experience пустое, грейд берётся из title."""
    today = date(2026, 4, 29)
    v = _v(experience="", title="Стажёр-аналитик")
    passed, _ = prefilter([v], criteria, today=today)
    assert len(passed) == 1


# --- Пре-фильтр: локация ---

def test_prefilter_rejects_other_city(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(location="Новосибирск")
    passed, rejected = prefilter([v], criteria, today=today)
    assert passed == []
    assert "локация" in rejected[0].reason


def test_prefilter_accepts_remote(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(location="Удалённо")
    passed, _ = prefilter([v], criteria, today=today)
    assert len(passed) == 1


def test_prefilter_accepts_moscow_hybrid(criteria: Criteria) -> None:
    today = date(2026, 4, 29)
    v = _v(location="Москва, гибрид")
    passed, _ = prefilter([v], criteria, today=today)
    assert len(passed) == 1


# --- Пре-фильтр: пустой вход ---

def test_prefilter_empty_input(criteria: Criteria) -> None:
    assert prefilter([], criteria) == ([], [])

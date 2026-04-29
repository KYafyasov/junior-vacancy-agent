"""Тесты ранжирования и mock LLM-клиента."""

from __future__ import annotations

from agent.llm.base import LLMClient, LLMError
from agent.llm.mock import MockLLMClient
from agent.models import Criteria, LLMScore, Vacancy
from agent.ranker import rank_vacancies


def _v(**overrides) -> Vacancy:
    base = {
        "id": "x",
        "title": "Junior Аналитик",
        "company": "TestCo",
        "location": "Москва",
        "employment": "full-time",
        "experience": "junior",
        "salary": "100 000 ₽",
        "published_at": "2026-04-20",
        "url": "https://example.com/v/x",
        "description": "Описание длиннее тридцати символов, чтобы не было штрафа.",
        "requirements": "Python, SQL, A/B-тестирование",
    }
    base.update(overrides)
    return Vacancy(**base)


# --- MockLLMClient ---

def test_mock_high_score_for_good_match() -> None:
    client = MockLLMClient()
    v = _v(requirements="Python, SQL, A/B-тестирование, pandas, обучение и менторинг")
    score = client.score_vacancy(v, Criteria(raw_text="test"))

    assert score.score >= 75
    assert score.verdict == "strong_match"
    assert score.red_flags == []
    assert any("Python" in p for p in score.pros)
    assert any("SQL" in p for p in score.pros)


def test_mock_detects_fake_junior_with_years_requirement() -> None:
    client = MockLLMClient()
    v = _v(
        title="Junior Data Analyst",
        requirements="Python, SQL. ОБЯЗАТЕЛЬНО: 3+ года коммерческого опыта.",
    )
    score = client.score_vacancy(v, Criteria(raw_text="test"))

    assert score.red_flags, "должен быть найден red flag по 3+ года опыта"
    assert score.score < 60
    assert score.verdict in ("weak_match", "skip")


def test_mock_detects_dax_red_flag() -> None:
    client = MockLLMClient()
    v = _v(requirements="Power BI с DAX от 4 лет")
    score = client.score_vacancy(v, Criteria(raw_text="test"))

    assert any("DAX" in flag for flag in score.red_flags)


def test_mock_does_not_flag_zero_or_one_year() -> None:
    """Опыт от 0 лет / 1 года для джуниора — норма, не red flag."""
    client = MockLLMClient()
    v = _v(requirements="Python, SQL, опыт от 0 лет, готовность учиться")
    score = client.score_vacancy(v, Criteria(raw_text="test"))

    year_flags = [f for f in score.red_flags if "опыт" in f]
    assert not year_flags


def test_mock_flags_off_topic_vacancy() -> None:
    client = MockLLMClient()
    v = _v(
        title="Junior Frontend Developer",
        requirements="React, TypeScript, Redux",
        description="Фронтенд-разработчик, описание длиннее тридцати символов.",
    )
    score = client.score_vacancy(v, Criteria(raw_text="test"))

    assert any("фронт" in c.lower() or "не из аналитики" in c.lower() for c in score.cons)


def test_mock_returns_correct_vacancy_id() -> None:
    client = MockLLMClient()
    v = _v(id="my-id-42")
    score = client.score_vacancy(v, Criteria(raw_text="test"))
    assert score.vacancy_id == "my-id-42"


# --- rank_vacancies ---

def test_rank_empty_input() -> None:
    assert rank_vacancies([], Criteria(raw_text="test"), MockLLMClient()) == []


def test_rank_sorts_by_score_desc() -> None:
    """Сильное совпадение должно быть выше слабого."""
    strong = _v(id="strong", requirements="Python, SQL, A/B, pandas, менторинг")
    weak = _v(id="weak", requirements="что-то непонятное")

    ranked = rank_vacancies([weak, strong], Criteria(raw_text="test"), MockLLMClient())

    assert [r.vacancy.id for r in ranked] == ["strong", "weak"]
    assert ranked[0].score.score >= ranked[1].score.score


def test_rank_handles_llm_failure_gracefully() -> None:
    """Если LLM падает — вакансия не теряется, получает score=0 + red_flag."""

    class FailingClient(LLMClient):
        name = "failing"

        def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
            raise LLMError("simulated network error")

    v = _v()
    ranked = rank_vacancies([v], Criteria(raw_text="test"), FailingClient())

    assert len(ranked) == 1
    assert ranked[0].score.score == 0
    assert ranked[0].score.verdict == "skip"
    assert any("LLM scoring failed" in f for f in ranked[0].score.red_flags)


def test_rank_progress_cb_called_for_each_vacancy() -> None:
    calls: list[tuple[int, int, str]] = []

    def cb(i: int, total: int, v: Vacancy) -> None:
        calls.append((i, total, v.id))

    items = [_v(id=str(i)) for i in range(3)]
    rank_vacancies(items, Criteria(raw_text="test"), MockLLMClient(), progress_cb=cb)

    assert len(calls) == 3
    assert [c[0] for c in calls] == [1, 2, 3]
    assert all(c[1] == 3 for c in calls)

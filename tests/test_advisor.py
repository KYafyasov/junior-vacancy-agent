"""Тесты второго прохода LLM (стратегия отклика)."""

from __future__ import annotations

from agent.advisor import recommend_strategy
from agent.llm.mock import MockLLMClient
from agent.models import Criteria, LLMScore, RankedVacancy, Vacancy


def _ranked(vid: str, score: int) -> RankedVacancy:
    v = Vacancy(
        id=vid,
        title=f"Junior {vid}",
        company=f"Co{vid}",
        location="Москва",
        employment="full-time",
        experience="junior",
        salary=None,
        published_at="2026-04-20",
        url=f"https://example.com/v/{vid}",
        description="d",
        requirements="r",
    )
    s = LLMScore(
        vacancy_id=vid, score=score, summary="s",
        pros=[], cons=[], red_flags=[], verdict="match",
    )
    return RankedVacancy(vacancy=v, score=s)


def test_strategy_returns_priority_order() -> None:
    ranked = [_ranked("a", 90), _ranked("b", 80), _ranked("c", 70)]
    strategy = recommend_strategy(ranked, Criteria(raw_text="t"), MockLLMClient())

    assert strategy is not None
    assert len(strategy.priority_order) == 3
    assert strategy.headline
    assert strategy.reasoning


def test_strategy_skipped_when_too_few_vacancies() -> None:
    """Если < 2 вакансий — стратегия не нужна, нечего сравнивать."""
    ranked = [_ranked("a", 90)]
    strategy = recommend_strategy(ranked, Criteria(raw_text="t"), MockLLMClient())
    assert strategy is None


def test_strategy_skipped_for_empty_input() -> None:
    assert recommend_strategy([], Criteria(raw_text="t"), MockLLMClient()) is None


def test_strategy_top_n_truncates() -> None:
    ranked = [_ranked(str(i), 100 - i) for i in range(10)]
    strategy = recommend_strategy(ranked, Criteria(raw_text="t"), MockLLMClient(), top_n=3)
    assert len(strategy.priority_order) == 3

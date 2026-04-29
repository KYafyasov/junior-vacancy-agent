"""Тесты генерации Markdown-отчёта."""

from __future__ import annotations

from agent.models import LLMScore, RankedVacancy, RejectedVacancy, Vacancy
from agent.report import ReportContext, build_report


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
        "description": "desc",
        "requirements": "Python, SQL",
    }
    base.update(overrides)
    return Vacancy(**base)


def _ctx(**overrides) -> ReportContext:
    base = dict(
        source_file="data/vacancies.csv",
        criteria_file="data/criteria.md",
        llm_backend="mock",
        loaded=22,
        broken=2,
        unique=20,
        duplicates=2,
        after_prefilter=15,
        rejected=5,
        ranked=15,
        load_errors=[],
    )
    base.update(overrides)
    return ReportContext(**base)


def _ranked(vacancy_id: str, score: int, **kwargs) -> RankedVacancy:
    s = LLMScore(
        vacancy_id=vacancy_id,
        score=score,
        summary=kwargs.get("summary", "summary"),
        pros=kwargs.get("pros", []),
        cons=kwargs.get("cons", []),
        red_flags=kwargs.get("red_flags", []),
        verdict=kwargs.get("verdict", "match"),
    )
    return RankedVacancy(vacancy=_v(id=vacancy_id), score=s)


def test_report_has_header_and_summary() -> None:
    md = build_report([], [], _ctx())
    assert "# Отчёт по вакансиям" in md
    assert "## Прохождение пайплайна" in md
    assert "Загружено строк" in md
    assert "| 22 |" in md  # loaded count


def test_report_top_section_lists_ranked() -> None:
    ranked = [_ranked("a", 90, verdict="strong_match"), _ranked("b", 70, verdict="match")]
    md = build_report(ranked, [], _ctx())

    assert "## Топ-2 вакансий" in md
    assert "score: 90/100" in md
    assert "score: 70/100" in md


def test_report_top_n_truncates() -> None:
    ranked = [_ranked(str(i), 100 - i) for i in range(10)]
    md = build_report(ranked, [], _ctx(), top_n=3)
    assert "## Топ-3 вакансий" in md


def test_report_includes_pros_cons_redflags() -> None:
    ranked = [_ranked(
        "x", 80,
        pros=["Python", "SQL"],
        cons=["краткое описание"],
        red_flags=["3+ лет опыта"],
    )]
    md = build_report(ranked, [], _ctx())

    assert "**Что подходит:**" in md
    assert "- Python" in md
    assert "**Что смущает:**" in md
    assert "**Красные флаги:**" in md
    assert "⚠ 3+ лет опыта" in md


def test_report_full_table() -> None:
    ranked = [_ranked("a", 90), _ranked("b", 50)]
    md = build_report(ranked, [], _ctx())
    assert "## Все оценённые вакансии" in md
    assert "| Score |" in md


def test_report_rejected_section() -> None:
    rejected = [RejectedVacancy(vacancy=_v(id="r"), reason="старая вакансия")]
    md = build_report([], rejected, _ctx())
    assert "## Отсеяно пре-фильтром" in md
    assert "старая вакансия" in md


def test_report_broken_section() -> None:
    md = build_report([], [], _ctx(load_errors=[(5, "title: missing")]))
    assert "## Битые строки" in md
    assert "Строка 5" in md


def test_report_no_ranked_yields_placeholder() -> None:
    md = build_report([], [], _ctx())
    assert "Нет оценённых вакансий" in md


def test_md_escape_pipes_in_table() -> None:
    """Если в title/company есть |, таблица не должна сломаться."""
    v = _v(id="z", title="Junior | Special", company="A|B")
    s = LLMScore(vacancy_id="z", score=50, summary="s", pros=[], cons=[], red_flags=[], verdict="match")
    md = build_report([RankedVacancy(vacancy=v, score=s)], [], _ctx())
    assert r"Junior \| Special" in md
    assert r"A\|B" in md

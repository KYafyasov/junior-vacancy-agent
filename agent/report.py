"""Генератор Markdown-отчёта.

Структура отчёта:
  1. Шапка: дата, источник, режим (mock / gemini).
  2. Сводка по этапам: загружено / битых / уникальных / прошли пре-фильтр / оценено.
  3. Топ-N вакансий с подробностями (score, summary, pros, cons, red flags, ссылка).
  4. Полная таблица всех оценённых вакансий.
  5. Отсеянные вакансии с причинами (для прозрачности).
  6. Битые строки.

Цель — чтобы по одному файлу было понятно, как агент пришёл к выводу
и какие данные он отбросил по дороге.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from agent.models import RankedVacancy, RejectedVacancy, Strategy


@dataclass
class ReportContext:
    """Метрики прохождения пайплайна — для шапки отчёта."""

    source_file: str
    criteria_file: str
    llm_backend: str
    loaded: int
    broken: int
    unique: int
    duplicates: int
    after_prefilter: int
    rejected: int
    ranked: int
    load_errors: list[tuple[int, str]]


def build_report(
    ranked: list[RankedVacancy],
    rejected: list[RejectedVacancy],
    ctx: ReportContext,
    *,
    top_n: int = 5,
    strategy: Strategy | None = None,
) -> str:
    """Собрать Markdown-отчёт по результатам ранжирования."""
    parts = [
        _header(ctx),
        _pipeline_summary(ctx),
        _strategy_section(strategy, ranked),
        _top_section(ranked, top_n),
        _all_table(ranked),
        _rejected_section(rejected),
        _broken_section(ctx.load_errors),
    ]
    return "\n\n".join(p for p in parts if p)


def _strategy_section(strategy: Strategy | None, ranked: list[RankedVacancy]) -> str:
    if strategy is None:
        return ""
    by_id = {r.vacancy.id: r.vacancy for r in ranked}
    lines = [
        "## Стратегия отклика",
        "",
        f"**{strategy.headline}**",
        "",
        "**Порядок отклика:**",
    ]
    for i, vid in enumerate(strategy.priority_order, start=1):
        v = by_id.get(vid)
        if v:
            lines.append(f"{i}. **{v.title}** — {v.company}")
        else:
            lines.append(f"{i}. (id {vid} не найден в ранжировании)")
    lines += ["", f"**Обоснование:** {strategy.reasoning}"]
    if strategy.portfolio_note:
        lines += ["", f"**Про портфель откликов:** {strategy.portfolio_note}"]
    return "\n".join(lines)


def _header(ctx: ReportContext) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return (
        f"# Отчёт по вакансиям\n\n"
        f"- **Дата:** {now}\n"
        f"- **Источник:** `{ctx.source_file}`\n"
        f"- **Критерии:** `{ctx.criteria_file}`\n"
        f"- **LLM:** {ctx.llm_backend}"
    )


def _pipeline_summary(ctx: ReportContext) -> str:
    lines = [
        "## Прохождение пайплайна",
        "",
        "| Этап | Кол-во |",
        "| --- | ---: |",
        f"| Загружено строк (валидных) | {ctx.loaded} |",
        f"| Битых строк | {ctx.broken} |",
        f"| Уникальных после дедупа | {ctx.unique} |",
        f"| Дубликатов отсеяно | {ctx.duplicates} |",
        f"| Прошли пре-фильтр | {ctx.after_prefilter} |",
        f"| Отсеяно пре-фильтром | {ctx.rejected} |",
        f"| Оценено через LLM | {ctx.ranked} |",
    ]
    return "\n".join(lines)


def _top_section(ranked: list[RankedVacancy], top_n: int) -> str:
    if not ranked:
        return "## Топ-вакансии\n\nНет оценённых вакансий."

    top = ranked[:top_n]
    parts = [f"## Топ-{len(top)} вакансий"]
    for i, r in enumerate(top, start=1):
        parts.append(_format_vacancy(i, r))
    return "\n\n".join(parts)


def _format_vacancy(rank: int, r: RankedVacancy) -> str:
    v = r.vacancy
    s = r.score
    salary = v.salary or "не указана"
    lines = [
        f"### {rank}. {v.title} — {v.company} (score: {s.score}/100, {s.verdict})",
        "",
        f"- **Локация:** {v.location}",
        f"- **Грейд:** {v.experience}",
        f"- **Зарплата:** {salary}",
        f"- **Опубликовано:** {v.published_at}",
        f"- **Ссылка:** {v.url}",
        "",
        f"**Резюме:** {s.summary}",
    ]
    if s.pros:
        lines += ["", "**Что подходит:**"] + [f"- {p}" for p in s.pros]
    if s.cons:
        lines += ["", "**Что смущает:**"] + [f"- {c}" for c in s.cons]
    if s.red_flags:
        lines += ["", "**Красные флаги:**"] + [f"- ⚠ {f}" for f in s.red_flags]
    return "\n".join(lines)


def _all_table(ranked: list[RankedVacancy]) -> str:
    if not ranked:
        return ""
    lines = [
        "## Все оценённые вакансии",
        "",
        "| # | Score | Verdict | Title | Company | Location |",
        "| ---: | ---: | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(ranked, start=1):
        v = r.vacancy
        lines.append(
            f"| {i} | {r.score.score} | {r.score.verdict} | "
            f"{_md_escape(v.title)} | {_md_escape(v.company)} | {_md_escape(v.location)} |"
        )
    return "\n".join(lines)


def _rejected_section(rejected: list[RejectedVacancy]) -> str:
    if not rejected:
        return ""
    lines = [
        "## Отсеяно пре-фильтром",
        "",
        "| Title | Company | Причина |",
        "| --- | --- | --- |",
    ]
    for r in rejected:
        lines.append(
            f"| {_md_escape(r.vacancy.title)} | {_md_escape(r.vacancy.company)} "
            f"| {_md_escape(r.reason)} |"
        )
    return "\n".join(lines)


def _broken_section(errors: list[tuple[int, str]]) -> str:
    if not errors:
        return ""
    lines = ["## Битые строки во входных данных", ""]
    for idx, msg in errors:
        lines.append(f"- Строка {idx}: {msg}")
    return "\n".join(lines)


def _md_escape(s: str) -> str:
    return s.replace("|", r"\|").replace("\n", " ")


def write_report(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

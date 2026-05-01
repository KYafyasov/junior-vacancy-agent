"""CLI: точка входа агента.

Команды:
  run     — полный пайплайн: load -> dedup -> prefilter -> rank -> report
  inspect — только load + dedup + prefilter, без LLM (для отладки)
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from agent.advisor import recommend_strategy
from agent.filters import deduplicate, prefilter
from agent.llm.base import LLMClient, LLMError
from agent.llm.cache import CachedLLMClient
from agent.llm.mock import MockLLMClient
from agent.loader import load_criteria, load_vacancies
from agent.logger import setup_logging
from agent.models import Vacancy
from agent.ranker import rank_vacancies
from agent.report import ReportContext, build_report, write_report

app = typer.Typer(help="Junior Vacancy Triage Agent — отбор и ранжирование вакансий.")
console = Console()
log = logging.getLogger(__name__)


@app.command()
def run(
    vacancies: Path = typer.Option(..., "--vacancies", "-v", exists=True, help="CSV или JSON с вакансиями"),
    criteria: Path = typer.Option(..., "--criteria", "-c", exists=True, help="Markdown с критериями кандидата"),
    output: Path = typer.Option(Path("reports/report.md"), "--output", "-o", help="Куда сохранить отчёт"),
    top: int = typer.Option(5, "--top", "-n", help="Сколько вакансий показать в топе"),
    use_mock: bool = typer.Option(False, "--mock", help="Использовать mock-LLM (без API-ключа)"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Не использовать кэш LLM-ответов"),
    log_file: Path = typer.Option(Path("reports/run.log"), "--log-file", help="Файл лога"),
) -> None:
    """Запустить полный пайплайн и сохранить Markdown-отчёт."""
    load_dotenv()
    setup_logging(log_file=log_file)

    console.rule("[bold]Junior Vacancy Triage Agent")
    log.info("Запуск: vacancies=%s, criteria=%s, mock=%s", vacancies, criteria, use_mock)

    load_result = load_vacancies(vacancies)
    crit = load_criteria(criteria)

    if not load_result.vacancies:
        console.print("[yellow]В файле нет валидных вакансий — отчёт всё равно сгенерируется со статусом.[/]")

    unique, duplicates = deduplicate(load_result.vacancies)
    passed, rejected = prefilter(unique, crit)

    client = _make_client(use_mock)
    if not no_cache:
        client = CachedLLMClient(client)

    ranked = []
    if passed:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True,
        ) as progress:
            task_id = progress.add_task(f"Оцениваю через {client.name}...", total=len(passed))

            def cb(i: int, total: int, v: Vacancy) -> None:
                progress.update(task_id, completed=i, description=f"[{i}/{total}] {v.title[:40]}")

            ranked = rank_vacancies(passed, crit, client, progress_cb=cb)

    strategy = None
    if len(ranked) >= 2:
        with console.status("Генерирую стратегию отклика..."):
            strategy = recommend_strategy(ranked, crit, client, top_n=top)

    ctx = ReportContext(
        source_file=str(vacancies),
        criteria_file=str(criteria),
        llm_backend=client.name,
        loaded=len(load_result.vacancies),
        broken=len(load_result.errors),
        unique=len(unique),
        duplicates=len(duplicates),
        after_prefilter=len(passed),
        rejected=len(rejected),
        ranked=len(ranked),
        load_errors=load_result.errors,
    )

    md = build_report(ranked, rejected, ctx, top_n=top, strategy=strategy)
    write_report(md, output)

    console.print(f"\n[green]✓[/] Отчёт сохранён: [bold]{output}[/]")
    if isinstance(client, CachedLLMClient):
        s = client.stats
        console.print(f"  кэш: {s['hits']} hits, {s['misses']} misses")
    _print_summary(ctx, ranked, top)


@app.command()
def inspect(
    vacancies: Path = typer.Option(..., "--vacancies", "-v", exists=True),
    criteria: Path = typer.Option(..., "--criteria", "-c", exists=True),
) -> None:
    """Прогнать только load + dedup + prefilter (без LLM). Для отладки данных."""
    load_dotenv()
    setup_logging()

    load_result = load_vacancies(vacancies)
    crit = load_criteria(criteria)
    unique, duplicates = deduplicate(load_result.vacancies)
    passed, rejected = prefilter(unique, crit)

    console.print(f"Загружено: [bold]{len(load_result.vacancies)}[/] вакансий, битых строк: {len(load_result.errors)}")
    console.print(f"Уникальных: [bold]{len(unique)}[/], дублей: {len(duplicates)}")
    console.print(f"Прошли пре-фильтр: [bold green]{len(passed)}[/], отсеяно: {len(rejected)}")

    if rejected:
        console.print("\n[bold]Отсеяны:[/]")
        for r in rejected:
            console.print(f"  - {r.vacancy.title} ({r.vacancy.company}): {r.reason}")


def _make_client(use_mock: bool) -> LLMClient:
    if use_mock:
        log.info("Используется MockLLMClient")
        return MockLLMClient()
    try:
        from agent.llm.gemini import GeminiClient
        return GeminiClient()
    except LLMError as e:
        console.print(f"[yellow]⚠ Gemini недоступен ({e}). Откат на --mock.[/]")
        return MockLLMClient()


def _print_summary(ctx: ReportContext, ranked: list, top_n: int) -> None:
    console.print()
    console.rule("[bold]Сводка")
    console.print(f"Загружено: {ctx.loaded} (битых: {ctx.broken})")
    console.print(f"После дедупа: {ctx.unique} (дублей убрано: {ctx.duplicates})")
    console.print(f"После пре-фильтра: {ctx.after_prefilter} (отсеяно: {ctx.rejected})")
    console.print(f"Оценено LLM: {ctx.ranked}")
    if ranked:
        console.print(f"\n[bold]Топ-{min(top_n, len(ranked))}:[/]")
        for i, r in enumerate(ranked[:top_n], start=1):
            console.print(f"  {i}. [{r.score.score}] {r.vacancy.title} — {r.vacancy.company} ({r.score.verdict})")


if __name__ == "__main__":
    try:
        app()
    except Exception as e:
        log.exception("Фатальная ошибка")
        console.print(f"[red]Ошибка:[/] {e}")
        sys.exit(1)

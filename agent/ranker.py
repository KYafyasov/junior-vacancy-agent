"""Оркестрация LLM-ранжирования: проходит по вакансиям, собирает оценки, сортирует.

Если LLM-вызов падает — вакансия не теряется: ей присваивается score=0
с red_flag "LLM scoring failed", и пайплайн идёт дальше. Это важно для
надёжности: один сбойный запрос не должен ронять весь отчёт.
"""

from __future__ import annotations

import logging

from agent.llm.base import LLMClient, LLMError
from agent.models import Criteria, LLMScore, RankedVacancy, Vacancy

log = logging.getLogger(__name__)


def rank_vacancies(
    vacancies: list[Vacancy],
    criteria: Criteria,
    client: LLMClient,
    *,
    progress_cb=None,
) -> list[RankedVacancy]:
    """Оценить и отсортировать вакансии по убыванию score.

    Args:
        vacancies: вакансии после пре-фильтра.
        criteria: критерии кандидата.
        client: реализация LLMClient (Gemini / Mock / любой другой).
        progress_cb: опц. callback (i, total, vacancy) для UI прогресса.
    """
    if not vacancies:
        log.info("Нет вакансий для ранжирования")
        return []

    log.info("Ранжирую %d вакансий через %s", len(vacancies), client.name)

    ranked: list[RankedVacancy] = []
    total = len(vacancies)

    for i, v in enumerate(vacancies, start=1):
        if progress_cb:
            progress_cb(i, total, v)

        try:
            score = client.score_vacancy(v, criteria)
        except LLMError as e:
            log.error("LLM сбой для вакансии %s (%s): %s", v.id, v.title, e)
            score = LLMScore(
                vacancy_id=v.id,
                score=0,
                summary=f"Не удалось оценить через LLM: {e}",
                pros=[],
                cons=[],
                red_flags=[f"LLM scoring failed: {type(e).__name__}"],
                verdict="skip",
            )
        ranked.append(RankedVacancy(vacancy=v, score=score))

    ranked.sort(key=lambda r: r.score.score, reverse=True)
    log.info("Ранжирование завершено: %d оценок", len(ranked))
    return ranked

"""Второй проход LLM: стратегический совет по топ-N вакансиям.

Это превращает агента из «классификатора с объяснением» в «советника»:
после независимого скоринга каждой вакансии (ranker) LLM ещё раз смотрит
на shortlist комплексно и решает, что откликать первым и почему. Score-порядок
может отличаться от рекомендуемого порядка отклика — например, если две
вакансии близки по score, но у одной лучше условия роста.
"""

from __future__ import annotations

import logging

from agent.llm.base import LLMClient, LLMError
from agent.models import Criteria, RankedVacancy, Strategy

log = logging.getLogger(__name__)


def recommend_strategy(
    ranked: list[RankedVacancy],
    criteria: Criteria,
    client: LLMClient,
    *,
    top_n: int = 5,
) -> Strategy | None:
    """Сгенерировать стратегию отклика по топ-N. None — если данных мало или LLM упал."""
    if len(ranked) < 2:
        log.info("Стратегия не нужна: вакансий меньше 2")
        return None

    top = ranked[:top_n]
    if not hasattr(client, "recommend_strategy"):
        log.warning("Клиент %s не поддерживает recommend_strategy", client.name)
        return None

    try:
        strategy = client.recommend_strategy(top, criteria)
        log.info("Стратегия получена: первый отклик — id=%s", strategy.priority_order[0] if strategy.priority_order else "?")
        return strategy
    except LLMError as e:
        log.error("LLM сбой на этапе advise: %s", e)
        return None

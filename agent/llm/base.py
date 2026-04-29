"""Абстракция LLM-клиента. Любой провайдер должен реализовать score_vacancy."""

from __future__ import annotations

from typing import Protocol

from agent.models import Criteria, LLMScore, Vacancy


class LLMClient(Protocol):
    """Контракт LLM-клиента: оценивает одну вакансию против критериев."""

    name: str

    def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
        """Вернуть оценку. Реализация может бросить LLMError при сбое."""
        ...


class LLMError(Exception):
    """Ошибка при обращении к LLM (network, rate-limit, invalid response)."""

"""Реальный LLM-клиент на Google Gemini.

Использует google-genai SDK. Получает structured output через response_schema —
это гарантирует валидный JSON под нашу LLMScore без post-парсинга строк.
Имеет retry на сетевые ошибки и таймаут на запрос.
"""

from __future__ import annotations

import json
import logging
import os
import time

from agent.llm.base import LLMClient, LLMError
from agent.models import Criteria, LLMScore, RankedVacancy, Strategy, Vacancy

log = logging.getLogger(__name__)


_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "score": {
            "type": "INTEGER",
            "description": "Оценка соответствия 0-100. 0 = совсем не подходит, 100 = идеально.",
        },
        "summary": {
            "type": "STRING",
            "description": "1-2 предложения: почему подходит или почему нет.",
        },
        "pros": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Почему вакансия подходит (короткие пункты).",
        },
        "cons": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Что может смущать или не покрыто.",
        },
        "red_flags": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Серьёзные сигналы против: фейковый грейд, скрытые требования, странные условия.",
        },
        "verdict": {
            "type": "STRING",
            "enum": ["strong_match", "match", "weak_match", "skip"],
        },
    },
    "required": ["score", "summary", "pros", "cons", "red_flags", "verdict"],
}


_STRATEGY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "headline": {"type": "STRING", "description": "1 предложение — главная рекомендация"},
        "priority_order": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "ID вакансий в порядке отклика (может отличаться от порядка score)",
        },
        "reasoning": {"type": "STRING", "description": "Почему именно такой порядок"},
        "portfolio_note": {"type": "STRING", "description": "Как варианты дополняют друг друга"},
    },
    "required": ["headline", "priority_order", "reasoning", "portfolio_note"],
}


_STRATEGY_PROMPT = """Ты — карьерный консультант. Кандидат уже получил топ-N вакансий
с индивидуальными оценками. Теперь дай СТРАТЕГИЧЕСКИЙ совет по shortlist'у.

# Критерии кандидата

{criteria}

# Shortlist (отсортирован по индивидуальному score, но ты можешь предложить другой порядок отклика)

```json
{top_json}
```

# Задача

1. priority_order: верни id вакансий в РЕКОМЕНДУЕМОМ порядке отклика.
   Это не обязательно тот же порядок, что и score! Учти:
   - Скорость найма (стажировки часто оформляют быстрее, junior дольше);
   - Риск: вакансия с red_flags может занять время на проверку — отклик первым рискован;
   - Диверсификация: разные компании/форматы выгоднее, чем 5 раз подать в один Яндекс.
2. headline: одна фраза — главная рекомендация (что делать ПЕРВЫМ ДЕЛОМ).
3. reasoning: 2-4 предложения — почему такой порядок.
4. portfolio_note: 1-2 предложения — как варианты дополняют друг друга.

Возвращай только JSON по схеме."""


_PROMPT_TEMPLATE = """Ты — карьерный консультант. Оцени, подходит ли вакансия кандидату.

# Критерии кандидата

{criteria}

# Вакансия

```json
{vacancy_json}
```

# Задача

1. Оцени соответствие по шкале 0-100.
2. Выпиши, что подходит (pros) и что смущает (cons).
3. Отдельно отметь red_flags — серьёзные сигналы против:
   - "junior" / "стажёр" в названии, но требуется 2+ года опыта в продакшене;
   - требование экспертного владения BI-инструментом (Tableau Expert, Power BI с DAX);
   - не та локация / только офис не в Москве;
   - вакансия не из аналитики (фронт, бэк, devops, 1С).
4. Дай verdict: strong_match (≥75), match (55-74), weak_match (40-54), skip (<40).
5. Краткое summary (1-2 предложения).

Будь строгим: фейковые джуны должны получать низкий score и red_flag.
Возвращай только JSON по схеме."""


class GeminiClient(LLMClient):
    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        request_delay_s: float = 4.5,
        max_retries: int = 3,
    ) -> None:
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise LLMError(
                "GEMINI_API_KEY не задан. Получите ключ на https://aistudio.google.com/apikey "
                "и положите в .env, либо запускайте с --mock."
            )
        try:
            from google import genai  # type: ignore
        except ImportError as e:
            raise LLMError("Не установлен google-genai. Запустите: pip install -r requirements.txt") from e

        self._genai = genai
        self._client = genai.Client(api_key=api_key)
        self._model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        self._request_delay_s = request_delay_s
        self._max_retries = max_retries
        self._last_request_at: float = 0.0

    def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
        self._respect_rate_limit()

        prompt = _PROMPT_TEMPLATE.format(
            criteria=criteria.raw_text,
            vacancy_json=json.dumps(self._vacancy_to_dict(vacancy), ensure_ascii=False, indent=2),
        )
        from google.genai import types  # type: ignore

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_RESPONSE_SCHEMA,
            temperature=0.2,
        )

        last_err: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                resp = self._client.models.generate_content(
                    model=self._model,
                    contents=prompt,
                    config=config,
                )
                return self._parse_response(vacancy.id, resp.text)
            except Exception as e:  # noqa: BLE001 — пробрасываем после ретраев
                last_err = e
                wait = 2 ** attempt
                log.warning(
                    "Gemini попытка %d/%d упала (%s), пауза %ds",
                    attempt, self._max_retries, type(e).__name__, wait,
                )
                time.sleep(wait)

        raise LLMError(f"Gemini не ответил после {self._max_retries} попыток: {last_err}")

    def _respect_rate_limit(self) -> None:
        """Free tier ~15 RPM → пауза ≥4 секунды между запросами."""
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self._request_delay_s:
            time.sleep(self._request_delay_s - elapsed)
        self._last_request_at = time.monotonic()

    def recommend_strategy(
        self, top: list[RankedVacancy], criteria: Criteria
    ) -> Strategy:
        """Второй проход: LLM смотрит на shortlist комплексно и даёт стратегию."""
        self._respect_rate_limit()
        from google.genai import types  # type: ignore

        items = [
            {
                "id": r.vacancy.id,
                "title": r.vacancy.title,
                "company": r.vacancy.company,
                "location": r.vacancy.location,
                "salary": r.vacancy.salary,
                "score": r.score.score,
                "verdict": r.score.verdict,
                "summary": r.score.summary,
                "pros": r.score.pros,
                "cons": r.score.cons,
                "red_flags": r.score.red_flags,
            }
            for r in top
        ]
        prompt = _STRATEGY_PROMPT.format(
            criteria=criteria.raw_text,
            top_json=json.dumps(items, ensure_ascii=False, indent=2),
        )
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_STRATEGY_SCHEMA,
            temperature=0.3,
        )

        last_err: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                resp = self._client.models.generate_content(
                    model=self._model, contents=prompt, config=config
                )
                if not resp.text:
                    raise LLMError("пустой ответ Gemini на стратегию")
                data = json.loads(resp.text)
                return Strategy(**data)
            except Exception as e:  # noqa: BLE001
                last_err = e
                wait = 2 ** attempt
                log.warning(
                    "Gemini strategy попытка %d/%d упала (%s), пауза %ds",
                    attempt, self._max_retries, type(e).__name__, wait,
                )
                time.sleep(wait)

        raise LLMError(f"Gemini strategy не ответил после {self._max_retries} попыток: {last_err}")

    @staticmethod
    def _vacancy_to_dict(v: Vacancy) -> dict:
        return {
            "id": v.id,
            "title": v.title,
            "company": v.company,
            "location": v.location,
            "employment": v.employment,
            "experience": v.experience,
            "salary": v.salary,
            "published_at": v.published_at.isoformat(),
            "description": v.description,
            "requirements": v.requirements,
        }

    @staticmethod
    def _parse_response(vacancy_id: str, text: str | None) -> LLMScore:
        if not text:
            raise LLMError("пустой ответ Gemini")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMError(f"невалидный JSON в ответе: {e}\n{text[:500]}") from e
        return LLMScore(vacancy_id=vacancy_id, **data)

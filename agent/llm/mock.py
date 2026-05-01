"""Детерминированный mock-LLM для запуска без API-ключа.

Это не «случайный mock»: он эвристически воспроизводит то, что должна делать
настоящая LLM — ищет в требованиях признаки фейкового junior-а (требование
3+ лет опыта, экспертный Tableau и т.п.), считает покрытие стека (Python,
SQL, A/B) и формирует осмысленную оценку. Используется для:
  - запуска без API-ключа (для ревьюера),
  - тестов (предсказуемые ответы),
  - fallback, если настоящая LLM недоступна.
"""

from __future__ import annotations

import re

from agent.llm.base import LLMClient
from agent.models import Criteria, LLMScore, RankedVacancy, Strategy, Vacancy


# Маркеры «фейкового джуна»: junior/intern в названии, но требования senior-уровня.
_RED_FLAG_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(\d+)\s*\+?\s*(год|года|лет)\b", re.I), "требуется опыт {match}"),
    (re.compile(r"от\s+(\d+)\s+(год|года|лет)", re.I), "требуется опыт от {match}"),
    (re.compile(r"tableau.{0,30}(эксперт|сертификат|expert|advanced)", re.I),
     "требуется экспертный уровень Tableau"),
    (re.compile(r"\bdax\b", re.I), "требуется Power BI с DAX (продвинутый уровень)"),
    (re.compile(r"\b(spark|hadoop|kafka)\b.{0,40}(production|прод|проде)", re.I),
     "требуется Spark/Hadoop в production"),
    (re.compile(r"\bphd\b|кандидат.{0,5}наук", re.I), "требуется PhD / научная степень"),
    (re.compile(r"опыт менеджмента|лидерский опыт", re.I), "требуется управленческий опыт"),
    (re.compile(r"vertica|greenplum", re.I), "узкоспециализированные DWH (Vertica/Greenplum)"),
]

# Положительные сигналы: совпадение со стеком кандидата.
_POSITIVE_SIGNALS = [
    (re.compile(r"\bpython\b", re.I), "Python в требованиях"),
    (re.compile(r"\bsql\b|postgres|clickhouse|mysql", re.I), "SQL в требованиях"),
    (re.compile(r"a/?b[\s-]*тест|a/?b[\s-]*test", re.I), "A/B-тестирование"),
    (re.compile(r"pandas|numpy", re.I), "pandas / numpy"),
    (re.compile(r"менторинг|обучение|ментор", re.I), "явно упомянуто менторство"),
]

_OFF_TOPIC = re.compile(r"frontend|react|typescript|1с\b|devops|kubernetes", re.I)


class MockLLMClient(LLMClient):
    name = "mock"

    def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
        haystack = f"{vacancy.title}\n{vacancy.description}\n{vacancy.requirements}"

        red_flags = self._detect_red_flags(haystack)
        pros, positive_hits = self._detect_positives(haystack)
        cons = self._detect_cons(vacancy, haystack)

        score = self._compute_score(positive_hits, red_flags, cons, vacancy)
        verdict = self._verdict(score, red_flags)
        summary = self._summary(vacancy, score, positive_hits, red_flags)

        return LLMScore(
            vacancy_id=vacancy.id,
            score=score,
            summary=summary,
            pros=pros,
            cons=cons,
            red_flags=red_flags,
            verdict=verdict,
        )

    @staticmethod
    def _detect_red_flags(text: str) -> list[str]:
        flags: list[str] = []
        for pattern, template in _RED_FLAG_PATTERNS:
            m = pattern.search(text)
            if not m:
                continue
            # Спец. логика для лет опыта: 0-1 год для junior — нормально.
            if "опыт" in template and m.lastindex and m.group(1).isdigit():
                years = int(m.group(1))
                if years <= 1:
                    continue
                flag = template.format(match=f"{years}+ лет")
            else:
                flag = template.format(match=m.group(0))
            if flag not in flags:
                flags.append(flag)
        return flags

    @staticmethod
    def _detect_positives(text: str) -> tuple[list[str], int]:
        pros: list[str] = []
        for pattern, label in _POSITIVE_SIGNALS:
            if pattern.search(text):
                pros.append(label)
        return pros, len(pros)

    @staticmethod
    def _detect_cons(vacancy: Vacancy, text: str) -> list[str]:
        cons: list[str] = []
        if _OFF_TOPIC.search(text):
            cons.append("упомянуты технологии не из аналитики (фронт/devops/1С)")
        if not vacancy.salary:
            cons.append("зарплата не указана")
        if len(vacancy.description) < 30:
            cons.append("очень краткое описание — мало контекста")
        return cons

    @staticmethod
    def _compute_score(
        positive_hits: int,
        red_flags: list[str],
        cons: list[str],
        vacancy: Vacancy,
    ) -> int:
        """Простая эвристика: 50 базовых + бонусы/штрафы. Зажимаем в [0, 100]."""
        score = 50
        score += positive_hits * 12          # до +60 за полное покрытие стека
        score -= len(red_flags) * 25         # каждый красный флаг сильно бьёт
        score -= len(cons) * 5
        if vacancy.experience == "intern":
            score += 3
        elif vacancy.experience == "junior":
            score += 5
        return max(0, min(100, score))

    @staticmethod
    def _verdict(score: int, red_flags: list[str]) -> str:
        if red_flags and score < 40:
            return "skip"
        if score >= 75:
            return "strong_match"
        if score >= 55:
            return "match"
        return "weak_match"

    def recommend_strategy(
        self, top: list[RankedVacancy], criteria: Criteria
    ) -> Strategy:
        """Mock-стратегия: используем score-порядок, генерируем разумный текст."""
        ids = [r.vacancy.id for r in top]
        first = top[0]
        companies = {r.vacancy.company for r in top}
        remote_count = sum(1 for r in top if "удал" in r.vacancy.location.lower())

        portfolio = (
            f"В шортлисте {len(companies)} разных компаний, "
            f"из них {remote_count} с удалёнкой — выборка диверсифицирована."
        )
        return Strategy(
            headline=f"Откликнись первым в {first.vacancy.company} — это лучший матч по score ({first.score.score}/100).",
            priority_order=ids,
            reasoning=(
                "Порядок совпадает со score: высокий балл = высокое соответствие "
                "стеку и грейду, нет красных флагов. Если первая компания не ответит "
                "за неделю — переходим ко второй."
            ),
            portfolio_note=portfolio,
        )

    @staticmethod
    def _summary(
        vacancy: Vacancy,
        score: int,
        positive_hits: int,
        red_flags: list[str],
    ) -> str:
        if red_flags:
            return (
                f"{vacancy.title} в {vacancy.company}: формально junior/intern, "
                f"но в требованиях найдены признаки senior-позиции "
                f"({len(red_flags)} красных флагов)."
            )
        if score >= 75:
            return (
                f"{vacancy.title} в {vacancy.company}: сильное совпадение по стеку "
                f"({positive_hits} ключевых признаков), уровень соответствует."
            )
        if score >= 55:
            return (
                f"{vacancy.title} в {vacancy.company}: подходит, но покрытие "
                f"стека неполное."
            )
        return (
            f"{vacancy.title} в {vacancy.company}: слабое совпадение, "
            f"стоит рассматривать только при отсутствии лучших опций."
        )

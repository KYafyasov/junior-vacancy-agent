"""Кэш LLM-ответов на диске.

Ключ = sha256(vacancy_url + criteria_text + model_name). Хранение — JSON-файл.
Инвалидация автоматическая: если меняется любая компонента ключа, ключ другой
и запрос идёт заново. Принудительный сброс — флагом --no-cache в CLI.

Реализован как декоратор: оборачивает любой LLMClient, не лезет в его внутрь.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from agent.llm.base import LLMClient
from agent.models import Criteria, LLMScore, RankedVacancy, Strategy, Vacancy

log = logging.getLogger(__name__)

_DEFAULT_CACHE_PATH = Path(".cache/llm_cache.json")


class CachedLLMClient(LLMClient):
    """Декоратор над любым LLMClient: на cache hit не вызывает базовый клиент."""

    def __init__(
        self,
        inner: LLMClient,
        cache_path: Path | None = None,
        model_signature: str | None = None,
    ) -> None:
        self._inner = inner
        self._path = cache_path or _DEFAULT_CACHE_PATH
        self._model_sig = model_signature or inner.name
        self._store: dict[str, dict] = self._load()
        self._hits = 0
        self._misses = 0

    @property
    def name(self) -> str:
        return f"{self._inner.name}+cache"

    def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
        key = self._make_key(vacancy, criteria)
        if key in self._store:
            self._hits += 1
            log.debug("cache hit для %s", vacancy.id)
            return LLMScore(**self._store[key])

        self._misses += 1
        score = self._inner.score_vacancy(vacancy, criteria)
        self._store[key] = score.model_dump()
        self._save()
        return score

    @property
    def stats(self) -> dict[str, int]:
        return {"hits": self._hits, "misses": self._misses}

    def recommend_strategy(
        self, top: list[RankedVacancy], criteria: Criteria
    ) -> Strategy:
        """Кэшируем стратегию по хешу top_ids + criteria."""
        if not hasattr(self._inner, "recommend_strategy"):
            raise AttributeError(f"inner client {self._inner.name} не поддерживает recommend_strategy")
        key = self._strategy_key(top, criteria)
        if key in self._store:
            self._hits += 1
            return Strategy(**self._store[key])
        self._misses += 1
        strategy = self._inner.recommend_strategy(top, criteria)
        self._store[key] = strategy.model_dump()
        self._save()
        return strategy

    def _strategy_key(self, top: list[RankedVacancy], c: Criteria) -> str:
        h = hashlib.sha256()
        h.update(b"strategy\0")
        h.update(self._model_sig.encode())
        h.update(b"\0")
        for r in top:
            h.update(f"{r.vacancy.id}:{r.score.score}".encode())
            h.update(b"|")
        h.update(b"\0")
        h.update(c.raw_text.encode())
        return h.hexdigest()

    def _make_key(self, v: Vacancy, c: Criteria) -> str:
        h = hashlib.sha256()
        h.update(self._model_sig.encode())
        h.update(b"\0")
        h.update(str(v.url).encode())
        h.update(b"\0")
        # Учитываем не только URL но и описание/требования — на случай, если
        # при том же URL контент вакансии обновился (другой score → другой ключ).
        h.update(v.description.encode())
        h.update(v.requirements.encode())
        h.update(b"\0")
        h.update(c.raw_text.encode())
        return h.hexdigest()

    def _load(self) -> dict[str, dict]:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            log.warning("кэш повреждён, начинаю с нуля: %s", e)
            return {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._store, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

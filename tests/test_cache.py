"""Тесты CachedLLMClient."""

from __future__ import annotations

from pathlib import Path

from agent.llm.base import LLMClient
from agent.llm.cache import CachedLLMClient
from agent.models import Criteria, LLMScore, Vacancy


def _v(**overrides) -> Vacancy:
    base = {
        "id": "x",
        "title": "Junior Аналитик",
        "company": "TestCo",
        "location": "Москва",
        "employment": "full-time",
        "experience": "junior",
        "salary": None,
        "published_at": "2026-04-20",
        "url": "https://example.com/v/x",
        "description": "desc",
        "requirements": "Python, SQL",
    }
    base.update(overrides)
    return Vacancy(**base)


class CountingClient(LLMClient):
    """LLMClient, считающий вызовы — для проверки cache hit / miss."""

    name = "counting"

    def __init__(self) -> None:
        self.calls = 0

    def score_vacancy(self, vacancy: Vacancy, criteria: Criteria) -> LLMScore:
        self.calls += 1
        return LLMScore(
            vacancy_id=vacancy.id,
            score=42,
            summary="cached",
            pros=["a"],
            cons=[],
            red_flags=[],
            verdict="match",
        )


def test_cache_hit_does_not_call_inner(tmp_path: Path) -> None:
    inner = CountingClient()
    cache = CachedLLMClient(inner, cache_path=tmp_path / "c.json")
    crit = Criteria(raw_text="test")
    v = _v()

    cache.score_vacancy(v, crit)  # miss
    cache.score_vacancy(v, crit)  # hit
    cache.score_vacancy(v, crit)  # hit

    assert inner.calls == 1
    assert cache.stats == {"hits": 2, "misses": 1}


def test_cache_persists_across_instances(tmp_path: Path) -> None:
    p = tmp_path / "c.json"
    inner1 = CountingClient()
    cache1 = CachedLLMClient(inner1, cache_path=p)
    crit = Criteria(raw_text="test")
    cache1.score_vacancy(_v(), crit)

    # Новый инстанс, тот же файл — должен прочитать.
    inner2 = CountingClient()
    cache2 = CachedLLMClient(inner2, cache_path=p)
    cache2.score_vacancy(_v(), crit)

    assert inner2.calls == 0
    assert cache2.stats["hits"] == 1


def test_cache_miss_when_criteria_change(tmp_path: Path) -> None:
    inner = CountingClient()
    cache = CachedLLMClient(inner, cache_path=tmp_path / "c.json")

    cache.score_vacancy(_v(), Criteria(raw_text="A"))
    cache.score_vacancy(_v(), Criteria(raw_text="B"))

    assert inner.calls == 2


def test_cache_miss_when_vacancy_content_changes(tmp_path: Path) -> None:
    inner = CountingClient()
    cache = CachedLLMClient(inner, cache_path=tmp_path / "c.json")
    crit = Criteria(raw_text="test")

    cache.score_vacancy(_v(requirements="Python"), crit)
    cache.score_vacancy(_v(requirements="Python, SQL"), crit)

    # Тот же URL, но другие requirements → должен быть miss.
    assert inner.calls == 2


def test_cache_miss_when_model_changes(tmp_path: Path) -> None:
    inner = CountingClient()
    cache_a = CachedLLMClient(inner, cache_path=tmp_path / "c.json", model_signature="model-a")
    cache_b = CachedLLMClient(inner, cache_path=tmp_path / "c.json", model_signature="model-b")
    crit = Criteria(raw_text="test")

    cache_a.score_vacancy(_v(), crit)
    cache_b.score_vacancy(_v(), crit)

    assert inner.calls == 2


def test_corrupted_cache_file_is_ignored(tmp_path: Path) -> None:
    p = tmp_path / "c.json"
    p.write_text("not a json {", encoding="utf-8")

    inner = CountingClient()
    cache = CachedLLMClient(inner, cache_path=p)
    cache.score_vacancy(_v(), Criteria(raw_text="t"))

    assert inner.calls == 1

"""Загрузка vacancies.csv / vacancies.json и criteria.md.

Битые строки не роняют пайплайн — они складываются в `errors` и логируются.
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from agent.criteria_parser import parse_frontmatter
from agent.models import Criteria, Vacancy

log = logging.getLogger(__name__)


@dataclass
class LoadResult:
    """Результат загрузки. `errors` — список (row_index, message) для битых строк."""

    vacancies: list[Vacancy]
    errors: list[tuple[int, str]]


def load_vacancies(path: Path) -> LoadResult:
    """Загрузить вакансии из CSV или JSON. Не падает на битых строках."""
    if not path.exists():
        raise FileNotFoundError(f"Файл вакансий не найден: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        rows = _read_csv(path)
    elif suffix == ".json":
        rows = _read_json(path)
    else:
        raise ValueError(f"Поддерживаются только .csv и .json, получено: {suffix}")

    if not rows:
        log.warning("Файл вакансий пустой: %s", path)
        return LoadResult(vacancies=[], errors=[])

    vacancies: list[Vacancy] = []
    errors: list[tuple[int, str]] = []
    for i, row in enumerate(rows, start=1):
        try:
            vacancies.append(Vacancy(**row))
        except ValidationError as e:
            msg = "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors())
            errors.append((i, msg))
            log.warning("Строка %d пропущена (валидация): %s", i, msg)
        except (TypeError, ValueError) as e:
            errors.append((i, str(e)))
            log.warning("Строка %d пропущена (parse): %s", i, e)

    log.info("Загружено вакансий: %d, битых строк: %d", len(vacancies), len(errors))
    return LoadResult(vacancies=vacancies, errors=errors)


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "vacancies" in data:
        data = data["vacancies"]
    if not isinstance(data, list):
        raise ValueError("JSON должен быть массивом или объектом с ключом 'vacancies'")
    return data


def load_criteria(path: Path) -> Criteria:
    """Загрузить criteria.md.

    Если в начале файла есть YAML-frontmatter `---...---`, оттуда читаются
    параметры пре-фильтра (target_grades, locations_allowed, max_age_days).
    Иначе используются дефолты модели Criteria. LLM получает весь raw_text.
    """
    if not path.exists():
        raise FileNotFoundError(f"Файл критериев не найден: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Файл критериев пустой: {path}")

    overrides = parse_frontmatter(text)
    return Criteria(raw_text=text, **overrides)

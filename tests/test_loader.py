"""Тесты загрузки vacancies.csv / vacancies.json и criteria.md."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.loader import load_criteria, load_vacancies


VALID_ROW = {
    "id": "1",
    "title": "Junior Аналитик",
    "company": "Yandex",
    "location": "Москва",
    "employment": "full-time",
    "experience": "junior",
    "salary": "100 000 ₽",
    "published_at": "2026-04-20",
    "url": "https://example.com/v/1",
    "description": "Описание",
    "requirements": "Python, SQL",
}


def _write_csv(path: Path, rows: list[dict]) -> None:
    import csv as _csv

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = _csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def test_load_csv_happy_path(tmp_path: Path) -> None:
    p = tmp_path / "v.csv"
    _write_csv(p, [VALID_ROW, {**VALID_ROW, "id": "2"}])

    result = load_vacancies(p)

    assert len(result.vacancies) == 2
    assert result.errors == []
    assert result.vacancies[0].title == "Junior Аналитик"
    assert result.vacancies[0].experience == "junior"


def test_load_json_happy_path(tmp_path: Path) -> None:
    p = tmp_path / "v.json"
    p.write_text(json.dumps([VALID_ROW]), encoding="utf-8")

    result = load_vacancies(p)

    assert len(result.vacancies) == 1
    assert result.vacancies[0].company == "Yandex"


def test_load_json_with_wrapper_object(tmp_path: Path) -> None:
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"vacancies": [VALID_ROW]}), encoding="utf-8")

    result = load_vacancies(p)

    assert len(result.vacancies) == 1


def test_broken_rows_collected_not_raised(tmp_path: Path) -> None:
    rows = [
        VALID_ROW,
        {**VALID_ROW, "id": "2", "title": ""},  # пустой title
        {**VALID_ROW, "id": "3", "published_at": "not-a-date"},  # битая дата
        {**VALID_ROW, "id": "4", "url": "not-a-url"},  # битый URL
    ]
    p = tmp_path / "v.csv"
    _write_csv(p, rows)

    result = load_vacancies(p)

    assert len(result.vacancies) == 1
    assert len(result.errors) == 3
    error_indices = {idx for idx, _ in result.errors}
    assert error_indices == {2, 3, 4}


def test_empty_file_returns_empty_result(tmp_path: Path) -> None:
    p = tmp_path / "v.csv"
    p.write_text("id,title,company,location,employment,experience,salary,published_at,url,description,requirements\n", encoding="utf-8")

    result = load_vacancies(p)

    assert result.vacancies == []
    assert result.errors == []


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_vacancies(tmp_path / "nope.csv")


def test_unsupported_extension(tmp_path: Path) -> None:
    p = tmp_path / "v.xml"
    p.write_text("<x/>", encoding="utf-8")
    with pytest.raises(ValueError, match=r"\.csv и \.json"):
        load_vacancies(p)


def test_real_dataset_loads(tmp_path: Path) -> None:
    """Прогон на реальном data/vacancies.csv проекта."""
    data_path = Path(__file__).parent.parent / "data" / "vacancies.csv"
    result = load_vacancies(data_path)
    # 24 строки в файле, из них 2 битые (#23 пустой title, #24 невалидная дата)
    assert len(result.vacancies) == 22
    assert len(result.errors) == 2


def test_load_criteria(tmp_path: Path) -> None:
    p = tmp_path / "c.md"
    p.write_text("# Критерии\n\nPython, SQL", encoding="utf-8")

    c = load_criteria(p)

    assert "Python" in c.raw_text
    assert c.target_grades == ["intern", "junior"]


def test_load_criteria_missing_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_criteria(tmp_path / "nope.md")


def test_load_criteria_empty_raises(tmp_path: Path) -> None:
    p = tmp_path / "c.md"
    p.write_text("   \n  \n", encoding="utf-8")
    with pytest.raises(ValueError, match="пустой"):
        load_criteria(p)

"""Тесты парсера frontmatter в criteria.md."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent.criteria_parser import FrontmatterError, parse_frontmatter
from agent.loader import load_criteria


def test_no_frontmatter_returns_empty() -> None:
    assert parse_frontmatter("# Просто markdown без frontmatter") == {}


def test_basic_scalar_and_int() -> None:
    text = "---\nlocale: ru\nmax_age_days: 60\n---\n\nbody"
    out = parse_frontmatter(text)
    assert out == {"locale": "ru", "max_age_days": 60}


def test_list_value() -> None:
    text = "---\ntarget_grades: [intern, junior]\n---\nbody"
    out = parse_frontmatter(text)
    assert out == {"target_grades": ["intern", "junior"]}


def test_comments_and_empty_lines_ignored() -> None:
    text = "---\n# header comment\n\nmax_age_days: 30  # inline comment\n---\nbody"
    out = parse_frontmatter(text)
    assert out == {"max_age_days": 30}


def test_invalid_line_raises() -> None:
    text = "---\njust a string with no colon\n---\nbody"
    with pytest.raises(FrontmatterError):
        parse_frontmatter(text)


def test_load_criteria_applies_frontmatter(tmp_path: Path) -> None:
    p = tmp_path / "c.md"
    p.write_text(
        "---\nmax_age_days: 14\ntarget_grades: [junior]\n---\n\n# Critera body",
        encoding="utf-8",
    )
    c = load_criteria(p)

    assert c.max_age_days == 14
    assert c.target_grades == ["junior"]
    assert "Critera body" in c.raw_text


def test_load_criteria_without_frontmatter_uses_defaults(tmp_path: Path) -> None:
    p = tmp_path / "c.md"
    p.write_text("# Just markdown", encoding="utf-8")
    c = load_criteria(p)

    assert c.max_age_days == 60  # default
    assert c.target_grades == ["intern", "junior"]


def test_real_criteria_loads_with_frontmatter() -> None:
    """Прогон на реальном data/criteria.md проекта."""
    p = Path(__file__).parent.parent / "data" / "criteria.md"
    c = load_criteria(p)
    assert c.max_age_days == 60
    assert "intern" in c.target_grades
    assert "junior" in c.target_grades
    assert any("моск" in loc.lower() for loc in c.locations_allowed)

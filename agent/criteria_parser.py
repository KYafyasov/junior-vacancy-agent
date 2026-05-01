"""Парсер YAML-frontmatter в criteria.md.

Извлекает машино-читаемые параметры пре-фильтра (грейды, локации,
max_age_days) из верхней секции `---...---`. LLM по-прежнему получает
весь сырой текст файла — frontmatter ему не мешает.

Зачем не просто YAML-конфиг отдельным файлом: мы хотим, чтобы у пользователя
был ОДИН файл с критериями, который и человеку читается, и машине парсится.
"""

from __future__ import annotations

import re
from typing import Any

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


class FrontmatterError(ValueError):
    """Невалидный frontmatter в criteria.md."""


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Вернуть dict с параметрами или {} если frontmatter отсутствует.

    Поддерживает только нужные нам типы:
      - skalar: `key: value`
      - list:   `key: [a, b, c]`
      - int:    `key: 60`
    """
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return {}

    body = m.group(1)
    out: dict[str, Any] = {}
    for line_no, raw in enumerate(body.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()  # убрать комментарии и пробелы
        if not line:
            continue

        if ":" not in line:
            raise FrontmatterError(f"строка {line_no}: ожидался 'key: value', получено {raw!r}")

        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()

        out[key] = _parse_value(value, line_no)
    return out


def _parse_value(value: str, line_no: int) -> Any:
    if value.startswith("[") and value.endswith("]"):
        items = value[1:-1].split(",")
        return [item.strip() for item in items if item.strip()]
    if value.isdigit():
        return int(value)
    return value

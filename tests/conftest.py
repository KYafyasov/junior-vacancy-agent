"""Общие фикстуры для тестов."""

from __future__ import annotations

import sys
from pathlib import Path

# Чтобы pytest нашёл пакет agent при запуске из корня проекта.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

"""Настройка логирования: stdout (rich) + файловый лог в reports/run.log."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from rich.logging import RichHandler


def setup_logging(log_file: Path | None = None, level: str | None = None) -> None:
    """Настроить корневой логгер. Идемпотентно: повторный вызов не плодит хэндлеры."""
    level = (level or os.getenv("LOG_LEVEL") or "INFO").upper()
    root = logging.getLogger()
    root.setLevel(level)

    # Чистим старые хэндлеры на случай повторного вызова (например, из тестов).
    for h in list(root.handlers):
        root.removeHandler(h)

    root.addHandler(RichHandler(rich_tracebacks=True, show_time=True, show_path=False))

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        root.addHandler(fh)

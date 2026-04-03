from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rich.logging import RichHandler


_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_FILE = _LOG_DIR / "trading_bot.log"
_CONFIGURED = False

_EXCLUDE_JSON_KEYS = frozenset(
    {
        "name",
        "msg",
        "args",
        "created",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "thread",
        "threadName",
        "exc_info",
        "exc_text",
        "stack_info",
        "taskName",
    }
)


class JsonLogFormatter(logging.Formatter):
    """Write one JSON object per line, including extra fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger_name": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _EXCLUDE_JSON_KEYS and not key.startswith("_"):
                if key in payload:
                    continue
                try:
                    json.dumps(value)
                    payload[key] = value
                except (TypeError, ValueError):
                    payload[key] = str(value)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging(*, verbose: bool = False) -> None:
    """Configure root logging: Rich console + JSON file under logs/."""
    global _CONFIGURED
    _LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.handlers.clear()
    console_level = logging.DEBUG if verbose else logging.INFO
    root.setLevel(logging.DEBUG)

    console = RichHandler(
        rich_tracebacks=True,
        show_path=False,
        markup=False,
    )
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter("%(message)s"))

    file_handler = logging.FileHandler(_LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(JsonLogFormatter())

    root.addHandler(console)
    root.addHandler(file_handler)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a module logger (call setup_logging first)."""
    return logging.getLogger(name)

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from trading_bot.bot.client import BinanceClient  # noqa: E402


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=BinanceClient)
    return client

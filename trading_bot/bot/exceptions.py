from __future__ import annotations

from typing import Any


class BotBaseException(Exception):
    """Base exception with message and optional context."""

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}


class ConfigurationError(BotBaseException):
    """Missing or invalid configuration (e.g. API keys)."""


class ValidationError(BotBaseException):
    """Invalid user input or request data."""


class BinanceAPIError(BotBaseException):
    """Binance REST API returned an error response."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        binance_code: int | str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        ctx = dict(context or {})
        if status_code is not None:
            ctx["status_code"] = status_code
        if binance_code is not None:
            ctx["binance_code"] = binance_code
        super().__init__(message, ctx)
        self.status_code = status_code
        self.binance_code = binance_code


class NetworkError(BotBaseException):
    """Connection failures, timeouts, or transport errors."""


class InsufficientFundsError(BinanceAPIError):
    """Specific Binance error when margin or balance is insufficient."""

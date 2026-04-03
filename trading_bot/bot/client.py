from __future__ import annotations

import os
import uuid
from decimal import Decimal
from typing import Any

import requests
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from dotenv import load_dotenv
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from trading_bot.bot.exceptions import (
    BinanceAPIError,
    ConfigurationError,
    InsufficientFundsError,
    NetworkError,
)
from trading_bot.bot.logging_config import get_logger
from trading_bot.bot.validators import OrderRequest

load_dotenv()

logger = get_logger(__name__)

_INSUFFICIENT_BALANCE_CODES = frozenset({-2019, -2018})


def _map_binance_exception(exc: BinanceAPIException) -> BinanceAPIError | InsufficientFundsError:
    code = exc.code
    msg = str(exc.message or exc)
    status = getattr(exc, "status_code", None)
    if code is not None and code in _INSUFFICIENT_BALANCE_CODES:
        return InsufficientFundsError(
            msg,
            status_code=status,
            binance_code=code,
            context={"response": getattr(exc, "response", None)},
        )
    return BinanceAPIError(
        msg,
        status_code=status,
        binance_code=code,
        context={"response": getattr(exc, "response", None)},
    )


def _map_request_exception(exc: BinanceRequestException) -> NetworkError:
    return NetworkError(str(exc), context={"original": repr(exc)})


def _map_requests_exception(exc: BaseException) -> NetworkError:
    return NetworkError(str(exc), context={"original": repr(exc)})


def _wrap_call(func: Any, *args: Any, **kwargs: Any) -> Any:
    try:
        return func(*args, **kwargs)
    except BinanceAPIException as e:
        raise _map_binance_exception(e) from e
    except BinanceRequestException as e:
        raise _map_request_exception(e) from e
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
        raise _map_requests_exception(e) from e


def _decimal_str(d: Decimal) -> str:
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s or "0"


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, NetworkError):
        return True
    if isinstance(exc, BinanceAPIError):
        return exc.status_code in (429, 500)
    return False


class BinanceClient:
    """Thin wrapper around python-binance for USD-M futures (testnet)."""

    def __init__(self) -> None:
        api_key = os.environ.get("BINANCE_API_KEY")
        secret_key = os.environ.get("BINANCE_SECRET_KEY")
        if not api_key or not secret_key:
            raise ConfigurationError(
                "BINANCE_API_KEY and BINANCE_SECRET_KEY must be set in the environment",
                context={"has_key": bool(api_key), "has_secret": bool(secret_key)},
            )
        # testnet=True routes futures REST to FUTURES_TESTNET_URL (testnet.binancefuture.com/fapi).
        self._client = Client(api_key, secret_key, testnet=True)

    def get_account_info(self) -> dict[str, Any]:
        return _wrap_call(self._client.futures_account)

    def get_symbol_info(self, symbol: str) -> dict[str, Any]:
        info = _wrap_call(self._client.futures_exchange_info)
        symbols = info.get("symbols") or []
        for s in symbols:
            if s.get("symbol") == symbol:
                return dict(s)
        raise BinanceAPIError(
            f"Symbol not found: {symbol}",
            status_code=404,
            binance_code=None,
            context={"symbol": symbol},
        )

    def get_order_book(self, symbol: str, limit: int = 5) -> dict[str, Any]:
        return _wrap_call(self._client.futures_order_book, symbol=symbol, limit=limit)

    def get_open_orders(self, symbol: str) -> list[dict[str, Any]]:
        raw = _wrap_call(self._client.futures_get_open_orders, symbol=symbol)
        return list(raw) if raw is not None else []

    def get_order_history(self, symbol: str, limit: int = 10) -> list[dict[str, Any]]:
        raw = _wrap_call(self._client.futures_get_all_orders, symbol=symbol, limit=limit)
        return list(raw) if raw is not None else []

    def place_order(self, order: OrderRequest) -> dict[str, Any]:
        return self._place_order_impl(order)

    @retry(
        retry=retry_if_exception(_retryable),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def _place_order_impl(self, order: OrderRequest) -> dict[str, Any]:
        correlation_id = str(uuid.uuid4())
        params = self._order_to_params(order)
        logger.debug(
            "place_order request",
            extra={"correlation_id": correlation_id, "params": params},
        )
        try:
            response = self._client.futures_create_order(**params)
        except BinanceAPIException as e:
            mapped = _map_binance_exception(e)
            if isinstance(mapped, InsufficientFundsError):
                raise mapped from e
            raise mapped from e
        except BinanceRequestException as e:
            raise _map_request_exception(e) from e
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            raise _map_requests_exception(e) from e

        logger.debug(
            "place_order response",
            extra={"correlation_id": correlation_id, "response": response},
        )
        return dict(response) if isinstance(response, dict) else {"raw": response}

    def _order_to_params(self, order: OrderRequest) -> dict[str, Any]:
        params: dict[str, Any] = {
            "symbol": order.symbol,
            "side": order.side,
            "quantity": _decimal_str(order.quantity),
        }
        if order.order_type == "MARKET":
            params["type"] = "MARKET"
        elif order.order_type == "LIMIT":
            params["type"] = "LIMIT"
            params["timeInForce"] = "GTC"
            params["price"] = _decimal_str(order.price)  # type: ignore[arg-type]
        else:
            params["type"] = "STOP"
            params["timeInForce"] = "GTC"
            params["price"] = _decimal_str(order.price)  # type: ignore[arg-type]
            params["stopPrice"] = _decimal_str(order.stop_price)  # type: ignore[arg-type]
        return params

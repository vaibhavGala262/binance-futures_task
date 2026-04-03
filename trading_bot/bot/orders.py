from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from trading_bot.bot.client import BinanceClient
from trading_bot.bot.logging_config import get_logger
from trading_bot.bot.validators import validate_order

logger = get_logger(__name__)


@dataclass
class OrderResult:
    order_id: int
    symbol: str
    side: str
    order_type: str
    quantity: Decimal
    price: Optional[Decimal]
    avg_price: Optional[Decimal]
    executed_qty: Decimal
    status: str
    timestamp: datetime
    raw_response: dict[str, Any]


def _parse_decimal(val: Any) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _raw_to_order_result(raw: dict[str, Any]) -> OrderResult:
    ts_raw = raw.get("updateTime") or raw.get("time") or 0
    try:
        ts_ms = int(ts_raw)
    except (TypeError, ValueError):
        ts_ms = 0
    ts = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc)
    oid = raw.get("orderId") or raw.get("order_id") or 0
    try:
        order_id = int(oid)
    except (TypeError, ValueError):
        order_id = 0
    qty = _parse_decimal(raw.get("origQty")) or Decimal("0")
    ex = _parse_decimal(raw.get("executedQty")) or Decimal("0")
    return OrderResult(
        order_id=order_id,
        symbol=str(raw.get("symbol", "")),
        side=str(raw.get("side", "")),
        order_type=str(raw.get("type", "")),
        quantity=qty,
        price=_parse_decimal(raw.get("price")),
        avg_price=_parse_decimal(raw.get("avgPrice")),
        executed_qty=ex,
        status=str(raw.get("status", "")),
        timestamp=ts,
        raw_response=dict(raw),
    )


def format_order_result(result: OrderResult) -> str:
    avg = f"{result.avg_price}" if result.avg_price is not None else "n/a"
    px = f"{result.price}" if result.price is not None else "n/a"
    return (
        f"Order {result.order_id} {result.symbol} {result.side} {result.order_type} "
        f"qty={result.quantity} price={px} avg={avg} executed={result.executed_qty} "
        f"status={result.status} at {result.timestamp.isoformat()}"
    )


class OrderService:
    def __init__(self, client: BinanceClient) -> None:
        self._client = client

    def _log_best_bid_ask(self, symbol: str) -> None:
        book = self._client.get_order_book(symbol, limit=5)
        bids = book.get("bids") or []
        asks = book.get("asks") or []
        best_bid = bids[0][0] if bids else None
        best_ask = asks[0][0] if asks else None
        logger.info(
            "Order book top",
            extra={"symbol": symbol, "best_bid": best_bid, "best_ask": best_ask},
        )

    def place_market_order(self, symbol: str, side: str, quantity: Decimal) -> OrderResult:
        req = validate_order(
            {"symbol": symbol, "side": side, "type": "MARKET", "quantity": quantity}
        )
        self._log_best_bid_ask(req.symbol)
        raw = self._client.place_order(req)
        result = _raw_to_order_result(raw)
        logger.info("Order placed", extra={"order_id": result.order_id, "status": result.status})
        return result

    def place_limit_order(
        self, symbol: str, side: str, quantity: Decimal, price: Decimal
    ) -> OrderResult:
        req = validate_order(
            {
                "symbol": symbol,
                "side": side,
                "type": "LIMIT",
                "quantity": quantity,
                "price": price,
            }
        )
        self._log_best_bid_ask(req.symbol)
        raw = self._client.place_order(req)
        result = _raw_to_order_result(raw)
        logger.info("Order placed", extra={"order_id": result.order_id, "status": result.status})
        return result

    def place_stop_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        req = validate_order(
            {
                "symbol": symbol,
                "side": side,
                "type": "STOP_LIMIT",
                "quantity": quantity,
                "price": price,
                "stop_price": stop_price,
            }
        )
        self._log_best_bid_ask(req.symbol)
        raw = self._client.place_order(req)
        result = _raw_to_order_result(raw)
        logger.info("Order placed", extra={"order_id": result.order_id, "status": result.status})
        return result

    def get_order_history(self, symbol: str, limit: int = 10) -> list[OrderResult]:
        rows = self._client.get_order_history(symbol, limit=limit)
        return [_raw_to_order_result(r) for r in rows]

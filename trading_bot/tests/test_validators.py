from __future__ import annotations

from decimal import Decimal

import pytest

from trading_bot.bot.exceptions import ValidationError as BotValidationError
from trading_bot.bot.validators import OrderRequest, validate_order


def test_valid_market_order() -> None:
    req = validate_order(
        {
            "symbol": "btcusdt",
            "side": "BUY",
            "type": "MARKET",
            "quantity": Decimal("0.001"),
        }
    )
    assert isinstance(req, OrderRequest)
    assert req.symbol == "BTCUSDT"
    assert req.order_type == "MARKET"


def test_valid_limit_order_with_price() -> None:
    req = validate_order(
        {
            "symbol": "ETHUSDT",
            "side": "SELL",
            "type": "LIMIT",
            "quantity": Decimal("1"),
            "price": Decimal("2000.50"),
        }
    )
    assert req.order_type == "LIMIT"
    assert req.price == Decimal("2000.50")


def test_limit_without_price_raises() -> None:
    with pytest.raises(BotValidationError) as excinfo:
        validate_order(
            {
                "symbol": "BTCUSDT",
                "side": "BUY",
                "type": "LIMIT",
                "quantity": Decimal("0.01"),
            }
        )
    assert "price" in str(excinfo.value.message).lower()


def test_stop_limit_without_stop_price_raises() -> None:
    with pytest.raises(BotValidationError):
        validate_order(
            {
                "symbol": "BTCUSDT",
                "side": "BUY",
                "type": "STOP_LIMIT",
                "quantity": Decimal("0.01"),
                "price": Decimal("50000"),
            }
        )


def test_negative_quantity_raises() -> None:
    with pytest.raises(BotValidationError):
        validate_order(
            {
                "symbol": "BTCUSDT",
                "side": "BUY",
                "type": "MARKET",
                "quantity": Decimal("-1"),
            }
        )


def test_invalid_symbol_raises() -> None:
    with pytest.raises(BotValidationError):
        validate_order(
            {
                "symbol": "BTCETH",
                "side": "BUY",
                "type": "MARKET",
                "quantity": Decimal("1"),
            }
        )


def test_invalid_side_raises() -> None:
    with pytest.raises(BotValidationError):
        validate_order(
            {
                "symbol": "BTCUSDT",
                "side": "HOLD",
                "type": "MARKET",
                "quantity": Decimal("1"),
            }
        )


def test_quantity_too_many_decimals_raises() -> None:
    with pytest.raises(BotValidationError):
        validate_order(
            {
                "symbol": "BTCUSDT",
                "side": "BUY",
                "type": "MARKET",
                "quantity": Decimal("0.123456789"),
            }
        )

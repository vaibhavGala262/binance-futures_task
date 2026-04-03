from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from trading_bot.bot.exceptions import BinanceAPIError
from trading_bot.bot.orders import OrderResult, OrderService


@pytest.fixture
def fake_order_response() -> dict:
    return {
        "orderId": 12345,
        "symbol": "BTCUSDT",
        "side": "BUY",
        "type": "MARKET",
        "origQty": "0.01",
        "price": "0",
        "avgPrice": "65000.1",
        "executedQty": "0.01",
        "status": "FILLED",
        "updateTime": 1_700_000_000_000,
    }


def test_place_market_order_returns_order_result(
    mock_client: MagicMock, fake_order_response: dict
) -> None:
    mock_client.get_order_book.return_value = {
        "bids": [["64000", "1"]],
        "asks": [["64100", "1"]],
    }
    mock_client.place_order.return_value = fake_order_response
    svc = OrderService(mock_client)
    result = svc.place_market_order("btcusdt", "BUY", Decimal("0.01"))
    assert isinstance(result, OrderResult)
    assert result.order_id == 12345
    assert result.symbol == "BTCUSDT"
    assert result.side == "BUY"
    assert result.executed_qty == Decimal("0.01")
    mock_client.place_order.assert_called_once()


def test_place_limit_order_passes_price_to_client(
    mock_client: MagicMock, fake_order_response: dict
) -> None:
    mock_client.get_order_book.return_value = {"bids": [], "asks": []}
    mock_client.place_order.return_value = fake_order_response
    svc = OrderService(mock_client)
    svc.place_limit_order("BTCUSDT", "SELL", Decimal("0.5"), Decimal("70000"))
    call_args = mock_client.place_order.call_args[0][0]
    assert call_args.order_type == "LIMIT"
    assert call_args.price == Decimal("70000")


def test_binance_api_error_propagates(mock_client: MagicMock) -> None:
    mock_client.get_order_book.return_value = {"bids": [], "asks": []}
    mock_client.place_order.side_effect = BinanceAPIError(
        "bad request", status_code=400, binance_code=-1102
    )
    svc = OrderService(mock_client)
    with pytest.raises(BinanceAPIError):
        svc.place_market_order("BTCUSDT", "BUY", Decimal("0.01"))


def test_get_order_history_returns_order_results(
    mock_client: MagicMock, fake_order_response: dict
) -> None:
    mock_client.get_order_history.return_value = [fake_order_response]
    svc = OrderService(mock_client)
    rows = svc.get_order_history("BTCUSDT", limit=5)
    assert len(rows) == 1
    assert isinstance(rows[0], OrderResult)
    assert rows[0].order_id == 12345

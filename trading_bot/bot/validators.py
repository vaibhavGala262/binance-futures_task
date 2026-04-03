from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, ValidationError as PydanticValidationError
from pydantic import Field, field_validator, model_validator

from trading_bot.bot.exceptions import ValidationError as BotValidationError

Side = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT", "STOP_LIMIT"]


class OrderRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    symbol: str
    side: Side
    order_type: OrderType = Field(alias="type")
    quantity: Decimal
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = Field(None, alias="stopPrice")

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("symbol must be a string")
        s = v.strip().upper()
        if not (s.endswith("USDT") or s.endswith("BUSD")):
            raise ValueError("symbol must end with USDT or BUSD")
        return s

    @field_validator("quantity")
    @classmethod
    def quantity_positive_and_precision(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("quantity must be greater than 0")
        tup = v.as_tuple()
        if tup.exponent < -8:
            raise ValueError("quantity may have at most 8 decimal places")
        return v

    @field_validator("price", "stop_price")
    @classmethod
    def optional_price_positive(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is None:
            return v
        if v <= 0:
            raise ValueError("must be greater than 0")
        return v

    @model_validator(mode="after")
    def require_prices_for_types(self) -> OrderRequest:
        if self.order_type in ("LIMIT", "STOP_LIMIT") and self.price is None:
            raise ValueError("price is required for LIMIT and STOP_LIMIT orders")
        if self.order_type == "STOP_LIMIT" and self.stop_price is None:
            raise ValueError("stop_price is required for STOP_LIMIT orders")
        return self


def validate_order(data: dict[str, Any]) -> OrderRequest:
    """
    Validate order payload. Raises trading_bot BotValidationError with a summary
    of field errors if Pydantic validation fails.
    """
    try:
        return OrderRequest.model_validate(data)
    except PydanticValidationError as e:
        lines: list[str] = []
        for err in e.errors():
            loc = ".".join(str(x) for x in err.get("loc", ()))
            msg = err.get("msg", "invalid")
            lines.append(f"{loc}: {msg}" if loc else msg)
        message = "Invalid order: " + "; ".join(lines) if lines else "Invalid order"
        raise BotValidationError(message, context={"errors": e.errors()}) from e

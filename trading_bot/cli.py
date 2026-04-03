from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Optional

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from trading_bot.bot.client import BinanceClient
from trading_bot.bot.exceptions import (
    BinanceAPIError,
    NetworkError,
    ValidationError as BotValidationError,
)
from trading_bot.bot.logging_config import setup_logging
from trading_bot.bot.orders import OrderService, format_order_result

app = typer.Typer(help="Binance Futures (testnet) trading CLI.")
console = Console()


def _decimal_opt(value: Optional[str]) -> Optional[Decimal]:
    if value is None or value == "":
        return None
    return Decimal(value)


@app.callback()
def main(
    ctx: typer.Context,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", help="Enable DEBUG logging."),
    ] = False,
) -> None:
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    setup_logging(verbose=verbose)


@app.command("place")
def place(
    ctx: typer.Context,
    symbol: Annotated[str, typer.Option("--symbol", help="Trading pair, e.g. BTCUSDT.")],
    side: Annotated[
        str,
        typer.Option("--side", help="Order side.", case_sensitive=False),
    ],
    order_type: Annotated[
        str,
        typer.Option("--type", help="MARKET, LIMIT, or STOP_LIMIT.", case_sensitive=False),
    ],
    quantity: Annotated[str, typer.Option("--quantity", help="Order quantity (decimal string).")],
    price: Annotated[
        Optional[str],
        typer.Option("--price", help="Limit / stop-limit limit price."),
    ] = None,
    stop_price: Annotated[
        Optional[str],
        typer.Option("--stop-price", help="Stop trigger price for STOP_LIMIT."),
    ] = None,
) -> None:
    try:
        qty_dec = Decimal(quantity)
    except Exception:
        console.print(Panel("--quantity must be a valid decimal", title="Validation Error", border_style="red"))
        raise typer.Exit(code=1)
    price_dec = _decimal_opt(price)
    stop_dec = _decimal_opt(stop_price)

    side_u = side.upper()
    typ = order_type.upper()
    if side_u not in ("BUY", "SELL"):
        console.print(Panel("--side must be BUY or SELL", title="Validation Error", border_style="red"))
        raise typer.Exit(code=1)
    if typ not in ("MARKET", "LIMIT", "STOP_LIMIT"):
        console.print(Panel("--type must be MARKET, LIMIT, or STOP_LIMIT", title="Validation Error", border_style="red"))
        raise typer.Exit(code=1)
    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold")
    summary.add_column()
    summary.add_row("Symbol", symbol)
    summary.add_row("Side", side_u)
    summary.add_row("Type", typ)
    summary.add_row("Quantity", quantity)
    summary.add_row("Price", price if price else "—")
    summary.add_row("Stop price", stop_price if stop_price else "—")
    console.print(
        Panel(summary, title="Order Request Summary", border_style="cyan", box=box.ROUNDED)
    )

    try:
        client = BinanceClient()
        svc = OrderService(client)
        with console.status("[bold green]Placing order...", spinner="dots"):
            if typ == "MARKET":
                result = svc.place_market_order(symbol, side_u, qty_dec)
            elif typ == "LIMIT":
                if price_dec is None:
                    console.print(Panel("LIMIT requires --price", style="red"))
                    raise typer.Exit(code=1)
                result = svc.place_limit_order(symbol, side_u, qty_dec, price_dec)
            elif typ == "STOP_LIMIT":
                if price_dec is None or stop_dec is None:
                    console.print(Panel("STOP_LIMIT requires --price and --stop-price", style="red"))
                    raise typer.Exit(code=1)
                result = svc.place_stop_limit_order(symbol, side_u, qty_dec, price_dec, stop_dec)
            else:
                console.print(Panel(f"Unsupported type: {typ}", style="red"))
                raise typer.Exit(code=1)
    except BotValidationError as e:
        console.print(Panel(str(e.message), title="Validation Error", border_style="red"))
        raise typer.Exit(code=1) from e
    except BinanceAPIError as e:
        console.print(
            Panel(
                f"{e.message}\n(status={e.status_code}, code={e.binance_code})",
                title="Binance API Error",
                border_style="red",
            )
        )
        raise typer.Exit(code=1) from e
    except NetworkError as e:
        console.print(
            Panel(
                f"{e.message}\nCheck connectivity; transient errors are retried automatically.",
                title="Network Error",
                border_style="yellow",
            )
        )
        raise typer.Exit(code=1) from e

    table = Table(title="Order placed", box=box.ROUNDED)
    table.add_column("Field", style="bold green")
    table.add_column("Value", style="green")
    table.add_row("Order ID", str(result.order_id))
    table.add_row("Status", result.status)
    table.add_row("Executed Qty", str(result.executed_qty))
    avg = str(result.avg_price) if result.avg_price is not None else "—"
    table.add_row("Avg Price", avg)
    console.print(table)
    console.print(f"[dim]{format_order_result(result)}[/dim]")


@app.command("history")
def history(
    symbol: Annotated[str, typer.Option("--symbol", help="Trading pair.")],
    limit: Annotated[int, typer.Option("--limit", help="Max orders to fetch.")] = 10,
) -> None:
    client = BinanceClient()
    svc = OrderService(client)
    rows = svc.get_order_history(symbol, limit=limit)
    table = Table(title=f"Recent orders — {symbol}", box=box.ROUNDED)
    for col in ("Order ID", "Side", "Type", "Qty", "Price", "Status", "Time"):
        table.add_column(col)
    for r in rows:
        table.add_row(
            str(r.order_id),
            r.side,
            r.order_type,
            str(r.quantity),
            str(r.price) if r.price is not None else "—",
            r.status,
            r.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
        )
    console.print(table)


@app.command("account")
def account() -> None:
    client = BinanceClient()
    info = client.get_account_info()
    assets = info.get("assets") or []
    usdt = next((a for a in assets if a.get("asset") == "USDT"), None)
    lines = []
    if usdt:
        lines.append(f"USDT wallet balance: {usdt.get('walletBalance', '—')}")
        lines.append(f"USDT available: {usdt.get('availableBalance', '—')}")
    else:
        lines.append("USDT asset row not found in response.")
    lines.append(f"Total initial margin: {info.get('totalInitialMargin', '—')}")
    lines.append(f"Total margin balance: {info.get('totalMarginBalance', '—')}")
    console.print(Panel("\n".join(lines), title="Account", border_style="green"))


@app.command("book")
def book(
    symbol: Annotated[str, typer.Option("--symbol", help="Trading pair.")],
    depth: Annotated[int, typer.Option("--depth", help="Order book depth.")] = 5,
) -> None:
    client = BinanceClient()
    ob = client.get_order_book(symbol, limit=depth)
    table = Table(title=f"Order book — {symbol}", box=box.ROUNDED)
    table.add_column("Side")
    table.add_column("Price")
    table.add_column("Qty")
    for price, qty in ob.get("bids") or []:
        table.add_row("[green]BID[/green]", str(price), str(qty))
    for price, qty in ob.get("asks") or []:
        table.add_row("[red]ASK[/red]", str(price), str(qty))
    console.print(table)


def run() -> None:
    app()


if __name__ == "__main__":
    run()

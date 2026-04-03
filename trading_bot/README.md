# Trading Bot — Binance Futures Testnet

A Typer-based CLI for placing and viewing USD-M **futures** orders on **Binance testnet**, with Pydantic validation, structured logging, and retries on transient API/network errors.

## Features

- Place **MARKET**, **LIMIT**, and **STOP_LIMIT** (futures `STOP`) orders on testnet
- **Pydantic v2** validation for order payloads (symbol suffix, decimals, conditional prices)
- **python-binance** client with `testnet=True` (futures base `https://testnet.binancefuture.com/fapi`)
- **Tenacity** retries on network failures and HTTP 429/500 from the API (up to 3 attempts, exponential backoff)
- **Rich** tables, panels, and spinners in the CLI
- **Dual logging**: human-readable console (INFO by default) and JSON lines in `logs/trading_bot.log` (DEBUG)
- **Custom exceptions** for configuration, validation, Binance API, network, and insufficient funds
- **Docker** image with Python 3.11 slim
- **pytest** coverage for validators and order service (mocked client)

## Project Structure

Repository root (what you clone) contains the Python **package** folder `trading_bot/`:

```text
<repo-root>/                    # e.g. primetrader_task or your GitHub clone folder
├── pyproject.toml              # optional: pip install -e .
├── trading_bot/
│   ├── bot/
```

Inner package layout:

```text
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance futures wrapper + retries
│   ├── orders.py          # OrderService + OrderResult
│   ├── validators.py     # OrderRequest + validate_order
│   ├── logging_config.py
│   └── exceptions.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_validators.py
│   └── test_orders.py
├── logs/                  # created at runtime (also created in Docker)
├── cli.py
├── requirements.txt
├── Dockerfile
├── .env.example
└── README.md
```

## Setup

### Prerequisites

- Python **3.11+** (3.11 matches the Docker image)
- A [Binance Futures testnet](https://testnet.binancefuture.com/) API key and secret

### Installation

```bash
git clone <your-repo-url>
cd <repo-root>                  # the folder that CONTAINS trading_bot/, not inside trading_bot/
python -m venv .venv
# Windows: .venv\Scripts\activate
# Unix: source .venv/bin/activate
pip install -r trading_bot/requirements.txt
# Recommended (works from any directory after this):
pip install -e .
```

Copy `trading_bot/.env.example` to `.env` at **repo root** (or next to where you run commands) and fill in keys — never commit `.env`.

### Why `python -m trading_bot.cli` might fail

Python looks for a **top-level package** named `trading_bot` on `sys.path`. That package is the **directory** `trading_bot/` (with `__init__.py`), whose **parent** must be on the import path.

| Your shell location | Result |
|---------------------|--------|
| **Repo root** (`cd` into the folder that *contains* `trading_bot/`) | Usually works: current directory is on `sys.path`, so `import trading_bot` finds `./trading_bot/`. |
| **Inside** `.../trading_bot/` (the package folder) | Fails: Python looks for `.../trading_bot/trading_bot/` and does not find it. Use `cd ..` or set `$env:PYTHONPATH=".."` (Windows PowerShell). |
| After **`pip install -e .`** from repo root | Works from **any** directory — the package is installed into your environment. |

### Usage (CLI)

From **repository root** (parent of the `trading_bot` package folder):

```bash
python -m trading_bot.cli --help
```

Windows PowerShell (repo root), if you did **not** run `pip install -e .`:

```powershell
$env:PYTHONPATH = "."
python -m trading_bot.cli --help
```

### Get Testnet API Keys

Create API keys on the official futures testnet: [https://testnet.binancefuture.com/](https://testnet.binancefuture.com/)

### Place a Market Order

```bash
python -m trading_bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a Limit Order

```bash
python -m trading_bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 70000
```

### Place a Stop-Limit Order

```bash
python -m trading_bot.cli place --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 65000 --stop-price 66000
```

### View Order History

```bash
python -m trading_bot.cli history --symbol BTCUSDT --limit 20
```

### View Account Balance

```bash
python -m trading_bot.cli account
```

### View Order Book (top bids / asks)

```bash
python -m trading_bot.cli book --symbol BTCUSDT --depth 5
```

Numeric flags such as `--quantity` and `--price` are passed as **decimal strings** (for example `--quantity 0.001`).

### Verbose (DEBUG) logging

```bash
python -m trading_bot.cli --verbose book --symbol BTCUSDT --depth 5
```

## Docker Usage

Build context must be the `trading_bot/` folder (where `Dockerfile` and `requirements.txt` live):

```bash
cd trading_bot
docker build -t trading-bot .
```

From **repository root** (where `.env` usually lives), run the image and pass keys:

```bash
cd ..   # back to repo root if you were in trading_bot/
docker run --rm --env-file .env trading-bot --help
docker run --rm --env-file .env trading-bot account
```

## Running Tests

From **repository root**:

```bash
pip install -r trading_bot/requirements.txt
pytest trading_bot/tests -v
```

## GitHub submission (checklist)

1. Create a **public** repository on GitHub.
2. On your machine, from **repository root** (folder containing `trading_bot/` and `pyproject.toml`):

   ```bash
   git init
   git add pyproject.toml trading_bot .gitignore
   git commit -m "Initial commit: Binance Futures testnet trading bot"
   git branch -M main
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```

3. **Do not** commit `.env`, keys, or personal log files with secrets. Use `.gitignore` at repo root.
4. For the assignment, attach **log excerpts** (MARKET + LIMIT) via the **Google Form**, or add a `sample_logs/` folder with **sanitized** JSON lines if allowed.
5. Paste the **repo URL** in the form.

## Logging

- **Console**: INFO by default (DEBUG if you pass `--verbose` on the CLI). Uses Rich for readable tracebacks and messages.
- **File**: `logs/trading_bot.log` under the package root (e.g. `trading_bot/logs/trading_bot.log`). Each line is a JSON object with `timestamp`, `level`, `logger_name`, `message`, and any extra fields (e.g. correlation IDs for `place_order`).

The `logs/` directory is created automatically if missing.

## Assumptions & Design Decisions

- **Pydantic v2**: Strong typing and clear validation errors; `validate_order` maps Pydantic errors into a single user-facing `ValidationError` message.
- **Tenacity**: Binance and network stacks are flaky; retrying 429/500 and connection issues avoids one-off failures without hiding permanent errors (other status codes are not retried).
- **Rich + Typer**: Readable CLI output (panels, tables, spinners) and a conventional, extensible command structure.
- **python-binance**: Widely used; `testnet=True` switches futures REST to the official testnet host used by the library’s `FUTURES_TESTNET_URL`.
- **JSON file logs**: Easy to ship to log aggregation; console stays human-oriented via Rich.

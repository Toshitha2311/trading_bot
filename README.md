# Binance Futures Testnet Trading Bot

A clean, modular Python CLI application for placing orders on the **Binance Futures Testnet (USDT-M)**. Built with separation of concerns in mind — the API client, order logic, validation, and CLI are all independent layers.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Low-level Binance REST client (HMAC signing, HTTP)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py  # Rotating file + console logging setup
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   ├── market_order_sample.log
│   └── limit_order_sample.log
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Register on Binance Futures Testnet

1. Visit **https://testnet.binancefuture.com** and register an account.
2. Go to **API Management** → click **Create** to generate a key pair.
3. Save your **API Key** and **Secret Key** — the secret is shown only once.

### 2. Clone / unzip and install dependencies

```bash
cd trading_bot
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> The only runtime dependency is `requests`. Python 3.9+ is required.

### 3. Set your credentials

```bash
export BINANCE_API_KEY="your_testnet_api_key_here"
export BINANCE_API_SECRET="your_testnet_api_secret_here"
```

On Windows (PowerShell):
```powershell
$env:BINANCE_API_KEY="your_testnet_api_key_here"
$env:BINANCE_API_SECRET="your_testnet_api_secret_here"
```

---

## How to Run

### Place a MARKET order

```bash
# Buy 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Sell 0.05 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.05
```

### Place a LIMIT order

```bash
# Sell 0.01 BTC with a GTC limit at $98,000
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 98000

# Buy 0.1 ETH with an IOC limit at $3,100
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT \
  --quantity 0.1 --price 3100 --time-in-force IOC
```

### Place a STOP_MARKET order (bonus order type)

```bash
# Trigger a market buy when BTC hits $68,000
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET \
  --quantity 0.01 --stop-price 68000
```

### Check account balances

```bash
python cli.py account
```

### List open orders

```bash
# All open orders
python cli.py open-orders

# Filter by symbol
python cli.py open-orders --symbol BTCUSDT
```

### Debug logging

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Example Output

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
────────────────────────────────────────────────────────────
────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID         : 3851290148
  Client Order ID  : testnet_abc123
  Symbol           : BTCUSDT
  Side             : BUY
  Type             : MARKET
  Status           : FILLED
  Original Qty     : 0.01
  Executed Qty     : 0.01
  Avg Fill Price   : 96412.5
────────────────────────────────────────────────────────────
  ✅  Order placed successfully!
────────────────────────────────────────────────────────────
```

---

## Logging

All activity is logged to **`logs/trading_bot.log`** using a rotating file handler (5 MB × 5 files). The log level is set with `--log-level` (default `INFO`).

Sample log lines:
```
2025-01-15 10:23:41 | INFO     | bot.orders | Market order requested: BUY BTCUSDT qty=0.01
2025-01-15 10:23:42 | INFO     | bot.client | Order placed: orderId=3851290148 status=FILLED
```

At `DEBUG` level, full request/response bodies are recorded (with the HMAC signature redacted).

---

## Assumptions

- **USDT-M perpetuals only** — symbols must end with `USDT` or `BUSD`.
- **Credentials via environment variables** — no `.env` or config-file parsing to avoid accidental secret leaks.
- **Quantities and prices** are passed as raw numbers and converted to `Decimal` internally to avoid floating-point drift.
- **Testnet only** — the base URL is hardcoded to `https://testnet.binancefuture.com`. To switch to mainnet, update `BASE_URL` in `bot/client.py` (and use mainnet credentials).
- **No leverage / margin management** — the bot places orders but does not manage position risk, liquidation levels, or margin mode.

---

## Architecture Overview

| Layer | Module | Responsibility |
|---|---|---|
| Transport | `bot/client.py` | HMAC signing, HTTP, raw JSON |
| Domain | `bot/orders.py` | Parameter construction, `OrderResult` |
| Validation | `bot/validators.py` | All input checks, raises `ValueError` |
| Observability | `bot/logging_config.py` | Handlers, formatters, rotation |
| Interface | `cli.py` | Argparse, user output, orchestration |

---

## Running Tests (optional)

```bash
pip install pytest
pytest tests/   # if tests/ directory is added
```

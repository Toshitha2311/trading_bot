#!/usr/bin/env python3
"""
cli.py — Command-line entry point for the Binance Futures Testnet trading bot.

Usage examples
--------------
  # Market buy 0.01 BTC
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit sell 0.01 BTC at 65000
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000

  # Stop-market buy 0.01 BTC when price hits 68000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 68000

  # Show account balances
  python cli.py account

  # List open orders for a symbol
  python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from decimal import Decimal
from typing import Optional

# ---------------------------------------------------------------------------
# Bootstrap: make sure the project root is on sys.path when running directly
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.client import BinanceClient, BinanceClientError
from bot.logging_config import setup_logging
from bot.orders import OrderManager, OrderResult
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_credentials() -> tuple[str, str]:
    """Read API key / secret from environment variables."""
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    if not api_key or not api_secret:
        print(
            "\n[ERROR] Missing API credentials.\n"
            "Please export the following environment variables before running:\n"
            "  export BINANCE_API_KEY=<your_testnet_api_key>\n"
            "  export BINANCE_API_SECRET=<your_testnet_api_secret>\n"
        )
        sys.exit(1)
    return api_key, api_secret


def _print_separator(char: str = "─", width: int = 60) -> None:
    print(char * width)


def _print_order_request(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal],
    stop_price: Optional[Decimal],
) -> None:
    _print_separator()
    print("  ORDER REQUEST SUMMARY")
    _print_separator()
    print(f"  Symbol     : {symbol}")
    print(f"  Side       : {side}")
    print(f"  Type       : {order_type}")
    print(f"  Quantity   : {quantity}")
    if price is not None:
        print(f"  Price      : {price}")
    if stop_price is not None:
        print(f"  Stop Price : {stop_price}")
    _print_separator()


def _print_order_result(result: OrderResult) -> None:
    _print_separator()
    print("  ORDER RESPONSE")
    _print_separator()
    print(f"  Order ID         : {result.order_id}")
    print(f"  Client Order ID  : {result.client_order_id}")
    print(f"  Symbol           : {result.symbol}")
    print(f"  Side             : {result.side}")
    print(f"  Type             : {result.order_type}")
    print(f"  Status           : {result.status}")
    print(f"  Original Qty     : {result.orig_qty}")
    print(f"  Executed Qty     : {result.executed_qty}")

    avg = float(result.avg_price)
    lmt = float(result.price)
    if avg:
        print(f"  Avg Fill Price   : {avg}")
    if lmt:
        print(f"  Limit Price      : {lmt}")
    _print_separator()
    print("  ✅  Order placed successfully!")
    _print_separator()
    print()


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_place(args: argparse.Namespace) -> None:
    """Handle the `place` sub-command."""
    # --- Validate inputs ---
    try:
        symbol = validate_symbol(args.symbol)
        side = validate_side(args.side)
        order_type = validate_order_type(args.type)
        quantity = validate_quantity(args.quantity)
        price = validate_price(args.price, order_type)
        stop_price = validate_stop_price(args.stop_price, order_type)
    except ValueError as exc:
        print(f"\n[VALIDATION ERROR] {exc}\n")
        logger.warning("Input validation failed: %s", exc)
        sys.exit(1)

    _print_order_request(symbol, side, order_type, quantity, price, stop_price)

    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key, api_secret)
    manager = OrderManager(client)

    try:
        if order_type == "MARKET":
            result = manager.place_market_order(symbol, side, quantity)
        elif order_type == "LIMIT":
            tif = (args.time_in_force or "GTC").upper()
            result = manager.place_limit_order(symbol, side, quantity, price, tif)
        elif order_type == "STOP_MARKET":
            result = manager.place_stop_market_order(symbol, side, quantity, stop_price)
        else:
            print(f"[ERROR] Unsupported order type: {order_type}")
            sys.exit(1)
    except BinanceClientError as exc:
        print(f"\n[API ERROR] Code {exc.code}: {exc.message}\n")
        logger.error("BinanceClientError: code=%s msg=%s", exc.code, exc.message)
        sys.exit(1)
    except Exception as exc:
        print(f"\n[ERROR] {exc}\n")
        logger.exception("Unexpected error during order placement.")
        sys.exit(1)

    _print_order_result(result)


def cmd_account(args: argparse.Namespace) -> None:
    """Handle the `account` sub-command."""
    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key, api_secret)

    try:
        data = client.get_account()
    except BinanceClientError as exc:
        print(f"\n[API ERROR] Code {exc.code}: {exc.message}\n")
        sys.exit(1)

    _print_separator()
    print("  ACCOUNT BALANCES (non-zero assets)")
    _print_separator()
    assets = [a for a in data.get("assets", []) if float(a.get("walletBalance", 0)) != 0]
    if not assets:
        print("  (no funded assets found)")
    for a in assets:
        print(f"  {a['asset']:<10} Wallet: {float(a['walletBalance']):.4f}  "
              f"Unrealised PnL: {float(a['unrealizedProfit']):.4f}")
    _print_separator()
    print()


def cmd_open_orders(args: argparse.Namespace) -> None:
    """Handle the `open-orders` sub-command."""
    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key, api_secret)

    symbol: Optional[str] = None
    if args.symbol:
        try:
            symbol = validate_symbol(args.symbol)
        except ValueError as exc:
            print(f"\n[VALIDATION ERROR] {exc}\n")
            sys.exit(1)

    try:
        orders = client.get_open_orders(symbol)
    except BinanceClientError as exc:
        print(f"\n[API ERROR] Code {exc.code}: {exc.message}\n")
        sys.exit(1)

    _print_separator()
    print(f"  OPEN ORDERS{' for ' + symbol if symbol else ''}")
    _print_separator()
    if not orders:
        print("  (no open orders)")
    for o in orders:
        print(
            f"  ID={o['orderId']}  {o['symbol']}  {o['side']}  {o['type']}  "
            f"qty={o['origQty']}  price={o['price']}  status={o['status']}"
        )
    _print_separator()
    print()


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Set the logging verbosity (default: INFO).",
    )

    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    # ---- place ----
    place_p = sub.add_parser("place", help="Place a new order.")
    place_p.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT.")
    place_p.add_argument(
        "--side", required=True, choices=["BUY", "SELL"], help="Order side."
    )
    place_p.add_argument(
        "--type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        dest="type",
        help="Order type.",
    )
    place_p.add_argument("--quantity", required=True, type=float, help="Contract quantity.")
    place_p.add_argument("--price", type=float, default=None, help="Limit price (LIMIT only).")
    place_p.add_argument(
        "--stop-price", type=float, default=None, dest="stop_price",
        help="Trigger price (STOP_MARKET only)."
    )
    place_p.add_argument(
        "--time-in-force", default="GTC", dest="time_in_force",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC).",
    )

    # ---- account ----
    sub.add_parser("account", help="Show account balances.")

    # ---- open-orders ----
    oo_p = sub.add_parser("open-orders", help="List open orders.")
    oo_p.add_argument("--symbol", default=None, help="Filter by symbol (optional).")

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    setup_logging(args.log_level)
    logger.debug("CLI args: %s", vars(args))

    dispatch = {
        "place": cmd_place,
        "account": cmd_account,
        "open-orders": cmd_open_orders,
    }

    handler = dispatch.get(args.command)
    if handler is None:
        parser.print_help()
        sys.exit(1)

    handler(args)


if __name__ == "__main__":
    main()

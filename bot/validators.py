"""
Input validation for trading bot CLI arguments.
All validation errors raise ValueError with a human-readable message.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Binance Futures common symbol suffix list (non-exhaustive; validation still
# happens server-side — this catches obvious typos early)
_USDT_SUFFIX = "USDT"
_BUSD_SUFFIX = "BUSD"


def validate_symbol(symbol: str) -> str:
    """Return the upper-cased symbol or raise ValueError."""
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    if len(symbol) < 5:
        raise ValueError(
            f"Symbol '{symbol}' looks too short. Example valid symbol: BTCUSDT"
        )
    if not symbol.endswith(_USDT_SUFFIX) and not symbol.endswith(_BUSD_SUFFIX):
        raise ValueError(
            f"Symbol '{symbol}' does not end with USDT or BUSD. "
            "Only USDT-M and BUSD-M perpetuals are supported."
        )
    return symbol


def validate_side(side: str) -> str:
    """Return the upper-cased side or raise ValueError."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}"
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Return the upper-cased order type or raise ValueError."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}"
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Parse and validate quantity; return a positive Decimal."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be positive, got {qty}.")
    return qty


def validate_price(price: Optional[str | float], order_type: str) -> Optional[Decimal]:
    """
    Validate price field.

    - MARKET and STOP_MARKET orders do not use a limit price (returns None).
    - LIMIT orders require a positive price.
    """
    order_type = order_type.strip().upper()
    if order_type in ("MARKET", "STOP_MARKET"):
        if price is not None:
            raise ValueError(f"Price should not be provided for {order_type} orders.")
        return None

    if price is None:
        raise ValueError(f"Price is required for {order_type} orders.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be positive, got {p}.")
    return p


def validate_stop_price(
    stop_price: Optional[str | float], order_type: str
) -> Optional[Decimal]:
    """Validate stop price; required only for STOP_MARKET orders."""
    if order_type.upper() != "STOP_MARKET":
        return None
    if stop_price is None:
        raise ValueError("--stop-price is required for STOP_MARKET orders.")
    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be positive, got {sp}.")
    return sp

"""
Order placement logic layer.

Sits between the CLI and the raw BinanceClient, building the correct parameter
set for each order type and returning a normalised OrderResult dataclass.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceClient, BinanceClientError

logger = logging.getLogger(__name__)


@dataclass
class OrderResult:
    """Normalised representation of a Binance order response."""

    order_id: int
    client_order_id: str
    symbol: str
    side: str
    order_type: str
    status: str
    orig_qty: str
    executed_qty: str
    avg_price: str
    price: str
    raw: Dict[str, Any] = field(repr=False)

    @classmethod
    def from_response(cls, data: Dict[str, Any]) -> "OrderResult":
        return cls(
            order_id=data.get("orderId", 0),
            client_order_id=data.get("clientOrderId", ""),
            symbol=data.get("symbol", ""),
            side=data.get("side", ""),
            order_type=data.get("type", ""),
            status=data.get("status", ""),
            orig_qty=data.get("origQty", "0"),
            executed_qty=data.get("executedQty", "0"),
            avg_price=data.get("avgPrice", "0"),
            price=data.get("price", "0"),
            raw=data,
        )


class OrderManager:
    """
    High-level order manager that delegates to BinanceClient.

    Args:
        client: An initialised BinanceClient instance.
    """

    def __init__(self, client: BinanceClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Public order methods
    # ------------------------------------------------------------------

    def place_market_order(
        self, symbol: str, side: str, quantity: Decimal
    ) -> OrderResult:
        """
        Place a MARKET order.

        Args:
            symbol:   Trading pair, e.g. 'BTCUSDT'.
            side:     'BUY' or 'SELL'.
            quantity: Contract quantity (positive Decimal).

        Returns:
            OrderResult with server response data.
        """
        logger.info("Market order requested: %s %s qty=%s", side, symbol, quantity)
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "MARKET",
            "quantity": str(quantity),
        }
        return self._execute(params)

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """
        Place a LIMIT order.

        Args:
            symbol:        Trading pair.
            side:          'BUY' or 'SELL'.
            quantity:      Contract quantity.
            price:         Limit price.
            time_in_force: GTC / IOC / FOK (default GTC).

        Returns:
            OrderResult with server response data.
        """
        logger.info(
            "Limit order requested: %s %s qty=%s price=%s tif=%s",
            side,
            symbol,
            quantity,
            price,
            time_in_force,
        )
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "LIMIT",
            "quantity": str(quantity),
            "price": str(price),
            "timeInForce": time_in_force,
        }
        return self._execute(params)

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        """
        Place a STOP_MARKET order (bonus order type).

        Args:
            symbol:     Trading pair.
            side:       'BUY' or 'SELL'.
            quantity:   Contract quantity.
            stop_price: Trigger price.

        Returns:
            OrderResult with server response data.
        """
        logger.info(
            "Stop-market order requested: %s %s qty=%s stopPrice=%s",
            side,
            symbol,
            quantity,
            stop_price,
        )
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "STOP_MARKET",
            "quantity": str(quantity),
            "stopPrice": str(stop_price),
        }
        return self._execute(params)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _execute(self, params: Dict[str, Any]) -> OrderResult:
        """Call the client, wrap errors, return an OrderResult."""
        try:
            raw = self._client.place_order(**params)
        except BinanceClientError:
            logger.exception("Binance API rejected the order.")
            raise
        except Exception:
            logger.exception("Unexpected error while placing order.")
            raise

        result = OrderResult.from_response(raw)
        logger.debug("OrderResult: %s", result)
        return result

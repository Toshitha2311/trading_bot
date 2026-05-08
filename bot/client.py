"""
Low-level Binance Futures Testnet REST client.

Wraps HMAC-SHA256 request signing and HTTP communication, exposing a clean
interface to the order layer above. Uses only the standard library plus
`requests` to keep the dependency footprint small.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000  # milliseconds


class BinanceClientError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceClient:
    """
    Minimal Binance USDT-M Futures Testnet REST client.

    Args:
        api_key:    Binance Testnet API key.
        api_secret: Binance Testnet API secret.
        timeout:    HTTP request timeout in seconds (default 10).
    """

    def __init__(self, api_key: str, api_secret: str, timeout: int = 10) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceClient initialised (base_url=%s)", BASE_URL)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Add timestamp, recvWindow and HMAC-SHA256 signature to params."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        """
        Send an HTTP request and return the parsed JSON body.

        Raises:
            BinanceClientError: on API-level errors (non-2xx or error JSON).
            requests.RequestException: on network / timeout failures.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{BASE_URL}{endpoint}"
        logger.debug("→ %s %s  params=%s", method.upper(), endpoint, _redact(params))

        try:
            response = self._session.request(
                method,
                url,
                params=params if method.upper() in ("GET", "DELETE") else None,
                data=params if method.upper() == "POST" else None,
                timeout=self._timeout,
            )
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method.upper(), endpoint)
            raise
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error: %s", exc)
            raise

        logger.debug(
            "← %s %s  status=%s  body=%s",
            method.upper(),
            endpoint,
            response.status_code,
            response.text[:500],
        )

        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return response.text  # should not reach here normally

        if isinstance(data, dict) and "code" in data and int(data["code"]) < 0:
            # Binance error responses use negative codes, e.g. {"code": -1121, "msg": "..."}
            raise BinanceClientError(data["code"], data.get("msg", "Unknown error"))

        if not response.ok:
            raise BinanceClientError(response.status_code, str(data))

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> int:
        """Return Binance server time as a Unix timestamp (ms)."""
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return exchange info including trading rules per symbol."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Return signed account information (balances, positions)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        """
        Place a new order on Binance Futures Testnet.

        Keyword arguments map directly to Binance API parameters, e.g.:
            symbol, side, type, quantity, price, timeInForce, stopPrice, etc.

        Returns:
            The parsed JSON order response from Binance.
        """
        logger.info(
            "Placing order: symbol=%s side=%s type=%s qty=%s price=%s",
            kwargs.get("symbol"),
            kwargs.get("side"),
            kwargs.get("type"),
            kwargs.get("quantity"),
            kwargs.get("price", "N/A"),
        )
        response = self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)
        logger.info(
            "Order placed: orderId=%s status=%s",
            response.get("orderId"),
            response.get("status"),
        )
        return response

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def get_open_orders(self, symbol: Optional[str] = None) -> Any:
        """Return all open orders, optionally filtered by symbol."""
        params = {"symbol": symbol} if symbol else {}
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)


# ------------------------------------------------------------------
# Utility
# ------------------------------------------------------------------

def _redact(params: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of params with the signature value masked."""
    out = dict(params)
    if "signature" in out:
        out["signature"] = "***"
    return out

from datetime import datetime, timezone
from threading import Lock
from typing import Any

from kiteconnect import KiteTicker

from broker.zerodha import KiteAPIError, ZerodhaBroker


class KiteMarketStream:
    def __init__(self) -> None:
        self._lock = Lock()
        self._ticker: KiteTicker | None = None
        self._status = "stopped"
        self._token_to_symbol: dict[int, str] = {}
        self._quotes: dict[str, dict[str, Any]] = {}
        self._last_error: str | None = None

    async def start(self, broker: ZerodhaBroker, symbols: list[str]) -> dict[str, Any]:
        if self._ticker is not None:
            raise KiteAPIError("A Kite market stream is already running; stop it first.")
        if not symbols:
            raise KiteAPIError("Provide at least one exchange-qualified symbol.")

        quote_data = await broker.fetch_quotes(symbols)
        token_to_symbol: dict[int, str] = {}
        for symbol in symbols:
            quote = quote_data.get(symbol)
            token = quote.get("instrument_token") if isinstance(quote, dict) else None
            if not isinstance(token, int):
                raise KiteAPIError(f"Kite returned no instrument token for {symbol}.")
            token_to_symbol[token] = symbol

        ticker = broker.create_ticker()
        ticker.on_connect = self._on_connect
        ticker.on_ticks = self._on_ticks
        ticker.on_close = self._on_close
        ticker.on_error = self._on_error

        with self._lock:
            self._ticker = ticker
            self._token_to_symbol = token_to_symbol
            self._quotes = {}
            self._status = "connecting"
            self._last_error = None

        try:
            ticker.connect(threaded=True)
        except (RuntimeError, ValueError) as exc:
            with self._lock:
                self._ticker = None
                self._status = "error"
                self._last_error = "Could not start Kite's WebSocket connection."
            raise KiteAPIError("Could not start Kite's WebSocket connection.") from exc

        return self.snapshot()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            ticker = self._ticker
            self._ticker = None
            self._token_to_symbol = {}
            self._status = "stopped"
        if ticker is not None:
            ticker.close()
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "status": self._status,
                "symbols": list(self._token_to_symbol.values()),
                "quotes": dict(self._quotes),
                "last_error": self._last_error,
            }

    def set_error(self, message: str) -> None:
        with self._lock:
            self._status = "error"
            self._last_error = message

    def _on_connect(self, websocket: Any, response: Any) -> None:
        with self._lock:
            tokens = list(self._token_to_symbol)
            self._status = "connected"
        websocket.subscribe(tokens)
        websocket.set_mode(websocket.MODE_QUOTE, tokens)

    def _on_ticks(self, websocket: Any, ticks: list[dict[str, Any]]) -> None:
        received_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            for tick in ticks:
                token = tick.get("instrument_token")
                symbol = self._token_to_symbol.get(token)
                if symbol is None:
                    continue
                last_trade_time = tick.get("last_trade_time")
                if isinstance(last_trade_time, datetime):
                    last_trade_time = last_trade_time.isoformat()
                self._quotes[symbol] = {
                    "symbol": symbol,
                    "last_price": tick.get("last_price"),
                    "last_trade_time": last_trade_time,
                    "received_at": received_at,
                    "data_status": "live",
                }

    def _on_close(self, websocket: Any, code: int, reason: str) -> None:
        with self._lock:
            self._status = "closed"

    def _on_error(self, websocket: Any, code: int, reason: str) -> None:
        with self._lock:
            self._status = "error"
            self._last_error = "Kite WebSocket connection reported an error."


market_stream = KiteMarketStream()


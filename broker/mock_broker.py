from typing import Any

from broker.base_broker import BaseBroker


class MockBroker(BaseBroker):
    """Clearly labeled development-only broker adapter."""

    async def authenticate(self, authorization_code: str) -> dict[str, Any]:
        return {
            "status": "mock_authenticated",
            "warning": "No real brokerage account was connected.",
        }

    async def fetch_holdings(self) -> list[dict[str, Any]]:
        return [
            {"symbol": "RELIANCE", "quantity": 10, "average_price": 2400.0, "current_price": 2485.0},
            {"symbol": "HDFCBANK", "quantity": 20, "average_price": 1580.0, "current_price": 1555.0},
        ]

    async def fetch_positions(self) -> list[dict[str, Any]]:
        return []

    async def fetch_quotes(self, symbols: list[str]) -> dict[str, Any]:
        prices = {"RELIANCE": 2485.0, "HDFCBANK": 1555.0, "TCS": 4020.0}
        return {
            symbol: {
                "price": prices.get(symbol),
                "data_status": "mock",
            }
            for symbol in symbols
        }

    async def fetch_profile(self) -> dict[str, Any]:
        return {"user_name": "Mock Investor", "data_status": "mock"}


from abc import ABC, abstractmethod
from typing import Any


class BaseBroker(ABC):
    @abstractmethod
    async def authenticate(self, authorization_code: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_holdings(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_positions(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_quotes(self, symbols: list[str]) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_profile(self) -> dict[str, Any]:
        raise NotImplementedError


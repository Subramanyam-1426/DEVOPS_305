from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarketSnapshot(BaseModel):
    symbol: str
    name: str
    value: float
    change_percent: float
    data_status: Literal["mock", "live", "delayed", "historical"] = "mock"
    timestamp: datetime = Field(default_factory=utc_now)


class Holding(BaseModel):
    symbol: str
    quantity: int
    average_price: float
    current_price: float

    @property
    def investment_value(self) -> float:
        return round(self.quantity * self.average_price, 2)

    @property
    def current_value(self) -> float:
        return round(self.quantity * self.current_price, 2)

    @property
    def profit_loss(self) -> float:
        return round(self.current_value - self.investment_value, 2)


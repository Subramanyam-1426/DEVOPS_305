from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from agents.groq_client import generate_with_groq
from analysis.market_data import get_mock_market_data


class DailyReport(BaseModel):
    title: str
    data_status: Literal["mock", "mixed", "live"]
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    market_overview: list[dict]
    summary: str
    warnings: list[str]


async def build_daily_report() -> DailyReport:
    snapshots = get_mock_market_data()
    market_overview = [snapshot.model_dump(mode="json") for snapshot in snapshots]
    lines = [
        f"{item.symbol}: {item.value:,.2f} ({item.change_percent:+.2f}%)"
        for item in snapshots
    ]

    prompt = (
        "Create a short non-technical pre-market market summary from only these "
        "mock development values. Clearly state that they are mock and not "
        "investment advice:\n"
        + "\n".join(lines)
    )
    generated = await generate_with_groq(prompt)
    fallback = (
        "Development report: NIFTY 50 and SENSEX show positive mock movement, "
        "while BANK NIFTY shows a negative mock movement."
    )

    return DailyReport(
        title="Daily Indian Market Sample Report",
        data_status="mock",
        market_overview=market_overview,
        summary=generated or fallback,
        warnings=[
            "All prices and indicators in this report are mock development data.",
            "This is analytical information, not a stock recommendation or guaranteed prediction.",
        ],
    )

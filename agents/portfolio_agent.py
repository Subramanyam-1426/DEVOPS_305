from broker.broker_factory import get_broker
from broker.zerodha import ZerodhaBroker
from config import settings
from database.models import Holding


async def get_portfolio() -> dict:
    if settings.use_mock_broker:
        return await get_mock_portfolio()

    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker) or not broker.is_authenticated:
        raise RuntimeError("Zerodha is not connected. Complete the Kite login first.")

    raw_holdings = await broker.fetch_holdings()
    holdings: list[dict] = []
    investment = 0.0
    current = 0.0

    for row in raw_holdings:
        holding = Holding(
            symbol=str(row["tradingsymbol"]),
            quantity=int(row["quantity"]),
            average_price=float(row["average_price"]),
            current_price=float(row["last_price"]),
        )
        investment += holding.investment_value
        current += holding.current_value
        holdings.append(
            holding.model_dump(mode="json")
            | {
                "exchange": row.get("exchange"),
                "investment_value": holding.investment_value,
                "current_value": holding.current_value,
                "profit_loss": holding.profit_loss,
            }
        )

    return {
        "data_status": "broker_snapshot",
        "holdings": holdings,
        "investment_value": round(investment, 2),
        "current_value": round(current, 2),
        "profit_loss": round(current - investment, 2),
        "warning": (
            "Prices are the broker's portfolio snapshot at request time, "
            "not a streaming quote."
        ),
    }


async def get_mock_portfolio() -> dict:
    broker = get_broker(settings.use_mock_broker)
    raw_holdings = await broker.fetch_holdings()
    holdings = [Holding(**holding) for holding in raw_holdings]
    investment = sum(holding.investment_value for holding in holdings)
    current = sum(holding.current_value for holding in holdings)

    return {
        "data_status": "mock",
        "holdings": [holding.model_dump(mode="json") | {
            "investment_value": holding.investment_value,
            "current_value": holding.current_value,
            "profit_loss": holding.profit_loss,
        } for holding in holdings],
        "investment_value": round(investment, 2),
        "current_value": round(current, 2),
        "profit_loss": round(current - investment, 2),
        "warning": "This portfolio is mock data. No real brokerage account is connected.",
    }

from datetime import datetime, timezone

from database.models import MarketSnapshot


MOCK_MARKET_SNAPSHOTS = [
    MarketSnapshot(symbol="NIFTY 50", name="NIFTY 50", value=24785.4, change_percent=0.62, data_status="mock"),
    MarketSnapshot(symbol="SENSEX", name="BSE SENSEX", value=81219.3, change_percent=0.48, data_status="mock"),
    MarketSnapshot(symbol="BANK NIFTY", name="BANK NIFTY", value=54880.1, change_percent=-0.18, data_status="mock"),
]


def get_mock_market_data() -> list[MarketSnapshot]:
    now = datetime.now(timezone.utc)
    return [snapshot.model_copy(update={"timestamp": now}) for snapshot in MOCK_MARKET_SNAPSHOTS]

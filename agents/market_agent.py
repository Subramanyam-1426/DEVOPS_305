from agents.report_agent import build_daily_report


async def get_market_overview() -> dict:
    report = await build_daily_report()
    return report.model_dump(mode="json")

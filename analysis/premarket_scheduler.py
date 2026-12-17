import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from analysis.indianapi import IndianAPIError
from analysis.premarket import (
    PremarketReportError,
    build_premarket_report,
    set_latest_premarket_report,
)
from config import settings
from notifications.premarket_delivery import (
    TelegramDeliveryError,
    send_premarket_message,
)

logger = logging.getLogger(__name__)
INDIA_TZ = ZoneInfo("Asia/Kolkata")
_scheduler: AsyncIOScheduler | None = None


async def run_scheduled_premarket_report() -> None:
    try:
        report = await build_premarket_report()
    except (IndianAPIError, PremarketReportError) as exc:
        logger.error("Scheduled pre-market report failed: %s", exc)
        return

    report["telegram_delivery"] = "pending"
    try:
        await send_premarket_message(report)
        report["telegram_delivery"] = "sent"
    except TelegramDeliveryError as exc:
        report["telegram_delivery"] = "failed"
        report["warnings"].append(str(exc))
        logger.error("Scheduled pre-market Telegram delivery failed: %s", exc)

    set_latest_premarket_report(report)


def start_premarket_scheduler() -> AsyncIOScheduler | None:
    global _scheduler
    if not settings.premarket_report_enabled:
        logger.info("Pre-market report scheduling is disabled.")
        _scheduler = None
        return None
    if not settings.indian_stocks_api_key:
        logger.warning("Pre-market report scheduling requires INDIANSTOCKSPIKEY.")
        _scheduler = None
        return None

    scheduler = AsyncIOScheduler(timezone=INDIA_TZ)
    scheduler.add_job(
        run_scheduled_premarket_report,
        CronTrigger(
            day_of_week="mon-fri",
            hour=settings.premarket_report_hour,
            minute=settings.premarket_report_minute,
            timezone=INDIA_TZ,
        ),
        id="weekday-premarket-report",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=300,
    )
    scheduler.start()
    _scheduler = scheduler
    logger.info(
        "Scheduled pre-market report for weekdays at %02d:%02d IST.",
        settings.premarket_report_hour,
        settings.premarket_report_minute,
    )
    return scheduler


def get_premarket_schedule_status() -> dict[str, object]:
    job = _scheduler.get_job("weekday-premarket-report") if _scheduler else None
    next_run = job.next_run_time.isoformat() if job and job.next_run_time else None
    return {
        "enabled": settings.premarket_report_enabled
        and bool(settings.indian_stocks_api_key),
        "running": bool(_scheduler and _scheduler.running),
        "schedule": (
            f"weekdays {settings.premarket_report_hour:02d}:"
            f"{settings.premarket_report_minute:02d} IST"
        ),
        "next_run_at": next_run,
        "telegram_configured": bool(
            settings.telegram_bot_token and settings.telegram_chat_id
        ),
    }

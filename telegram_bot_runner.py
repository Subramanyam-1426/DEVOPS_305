import asyncio

from notifications.telegram_bot import build_application
from utils.logger import get_logger

logger = get_logger(__name__)


def run() -> None:
    application = build_application()
    logger.info("Starting Telegram polling mode")
    application.run_polling(close_loop=False)

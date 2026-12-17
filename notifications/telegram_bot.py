import httpx
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from agents.portfolio_agent import get_portfolio
from agents.telegram_assistant import (
    TelegramAssistantError,
    answer_telegram_message,
)
from analysis.indianapi import IndianAPIError
from analysis.premarket import fetch_trending_summary
from broker.zerodha import KiteAPIError
from config import settings
from notifications.premarket_delivery import format_premarket_message


def authorized(update: Update) -> bool:
    if not settings.telegram_chat_id:
        return False
    chat_id = str(update.effective_chat.id) if update.effective_chat else ""
    return chat_id == settings.telegram_chat_id


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    await update.message.reply_text(
        "Personal AI Stock Market Agent is ready.\n"
        "You can ask questions in normal words or use /help for examples."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    await update.message.reply_text(
        "/start - Start\n"
        "/help - Show commands\n"
        "/market - Market overview\n"
        "/portfolio - Portfolio summary (data status shown)\n"
        "/profit - Portfolio profit/loss (data status shown)\n"
        "/report - Market movers\n"
        "/premarket - Latest low-price pre-market watchlist\n"
        "\nAsk naturally, for example:\n"
        "- What is VMART's price?\n"
        "- Which low-priced stocks are falling?\n"
        "- Show my portfolio profit or loss\n"
        "- What did the pre-market report say?\n"
        "Fresh stock lookups use IndianAPI provider snapshots; prices are not "
        "guaranteed live ticks."
    )


async def _reply_with_latest_premarket(update: Update) -> None:
    if update.message is None:
        return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "http://127.0.0.1:8000/market/premarket/latest"
            )
            response.raise_for_status()
            report = response.json()
    except httpx.HTTPStatusError as exc:
        await update.message.reply_text(
            f"Could not read the pre-market report (HTTP {exc.response.status_code})."
        )
        return
    except httpx.RequestError:
        await update.message.reply_text(
            "The local stock app is not reachable. Keep its server running and try again."
        )
        return
    except ValueError:
        await update.message.reply_text(
            "The local stock app returned an invalid report response."
        )
        return

    if not isinstance(report, dict):
        await update.message.reply_text(
            "The local stock app returned an invalid report response."
        )
        return
    if report.get("available") is False:
        await update.message.reply_text(
            "No pre-market report is available yet. It is scheduled for 08:30 IST "
            "on weekdays; keep the local app running."
        )
        return
    await update.message.reply_text(format_premarket_message(report))


async def premarket(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    await _reply_with_latest_premarket(update)


def is_premarket_question(text: str) -> bool:
    normalized = text.casefold()
    explicit_premarket = any(
        phrase in normalized
        for phrase in (
            "premarket",
            "pre-market",
            "before market",
            "watchlist",
        )
    )
    asks_about_tomorrow_stocks = "tomorrow" in normalized and any(
        phrase in normalized for phrase in ("stock", "stocks", "share", "shares")
    )
    return explicit_premarket or asks_about_tomorrow_stocks


async def text_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if not authorized(update) or update.message is None:
        return
    text = update.message.text or ""
    if is_premarket_question(text):
        await _reply_with_latest_premarket(update)
        return
    try:
        answer = await answer_telegram_message(text)
    except TelegramAssistantError as exc:
        await update.message.reply_text(str(exc))
        return
    await update.message.reply_text(answer)


async def market(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    try:
        summary = await fetch_trending_summary()
    except IndianAPIError as exc:
        await update.message.reply_text(f"Market data unavailable: {exc}")
        return
    lines = [
        "Indian market movers — IndianAPI provider snapshot",
        f"As of: {summary['as_of']}",
        "Movement is provider-reported; it is not a forecast or live tick.",
    ]
    for label, key in (("Top gainers", "gainers"), ("Top losers", "losers")):
        lines.append(f"\n{label}:")
        movers = summary[key]
        if not movers:
            lines.append("- No candidates returned.")
            continue
        for item in movers[:5]:
            change = item["change_percent"]
            change_text = (
                f"{change:+.2f}%"
                if isinstance(change, (float, int))
                else "change unavailable"
            )
            lines.append(
                f"- {item['company']} ({item['symbol']}): "
                f"INR {item['price_inr']:.2f}, {change_text}"
            )
    await update.message.reply_text("\n".join(lines))


async def portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    try:
        portfolio_data = await get_portfolio()
    except (KiteAPIError, RuntimeError) as exc:
        await update.message.reply_text(str(exc))
        return
    holdings = portfolio_data["holdings"]
    lines = ["PORTFOLIO", f"Data status: {portfolio_data['data_status']}"]
    for holding in holdings:
        lines.append(
            f"{holding['symbol']}: {holding['quantity']} shares, "
            f"P/L INR {holding['profit_loss']:,.2f}"
        )
    lines.append(portfolio_data["warning"])
    await update.message.reply_text("\n".join(lines))


async def profit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    try:
        portfolio_data = await get_portfolio()
    except (KiteAPIError, RuntimeError) as exc:
        await update.message.reply_text(str(exc))
        return
    await update.message.reply_text(
        f"PORTFOLIO ({portfolio_data['data_status']})\n"
        f"Investment: INR {portfolio_data['investment_value']:,.2f}\n"
        f"Current: INR {portfolio_data['current_value']:,.2f}\n"
        f"Profit/Loss: INR {portfolio_data['profit_loss']:,.2f}\n"
        f"{portfolio_data['warning']}"
    )


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await market(update, context)


def build_application() -> Application:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured.")
    application = Application.builder().token(settings.telegram_bot_token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("market", market))
    application.add_handler(CommandHandler("portfolio", portfolio))
    application.add_handler(CommandHandler("profit", profit))
    application.add_handler(CommandHandler("report", report))
    application.add_handler(CommandHandler("premarket", premarket))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, text_message)
    )
    return application

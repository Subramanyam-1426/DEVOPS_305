from typing import Any

import httpx

from config import settings


class TelegramDeliveryError(RuntimeError):
    pass


def _format_candidate(candidate: dict[str, Any]) -> str:
    change = candidate.get("change_percents")
    change_text = f"{change:+.2f}%" if isinstance(change, (float, int)) else "n/a"
    line = (
        f"- {candidate['company']} ({candidate['symbol']}, {candidate['exchange']}): "
        f"INR {candidate['price_inr']:.2f}, {change_text} previous session"
    )
    trend = candidate.get("provider_rating")
    if trend:
        line += f"; provider trend: {trend}"
    news = candidate.get("recent_news") or []
    if news:
        line += f"\n  News: {news[0]['title']}"
        if news[0].get("url"):
            line += f"\n  {news[0]['url']}"
    return line


def format_premarket_message(report: dict[str, Any]) -> str:
    lines = [
        f"{report['title']} — {report['generated_at']}",
        (
            f"Price ceiling: INR {report['price_ceiling_inr']:.0f}; "
            f"{report['candidate_count']} candidates from {report['coverage']}."
        ),
        (
            "Movement is from the provider's latest session, not a forecast "
            "or a buy/sell instruction."
        ),
    ]
    sections = (
        ("Positive previous-session movement", "positive_previous_session_signals"),
        ("Negative previous-session movement", "negative_previous_session_signals"),
        ("Neutral/unavailable movement", "neutral_or_unavailable_signals"),
    )
    for title, key in sections:
        lines.append(f"\n{title}:")
        candidates = report.get(key, [])
        if not candidates:
            lines.append("- None")
        else:
            lines.extend(_format_candidate(candidate) for candidate in candidates[:4])
            if len(candidates) > 4:
                lines.append(f"- {len(candidates) - 4} more shown on the local dashboard.")
    if report.get("warnings"):
        lines.append("\nNotes:")
        lines.extend(f"- {warning}" for warning in report["warnings"][:3])
    return "\n".join(lines)[:3900]


async def send_premarket_message(report: dict[str, Any]) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        raise TelegramDeliveryError(
            "Telegram delivery requires a bot token and configured chat ID."
        )

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": format_premarket_message(report),
                    "disable_web_page_preview": True,
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise TelegramDeliveryError(
            f"Telegram rejected the report with HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise TelegramDeliveryError("Could not reach Telegram to deliver the report.") from exc
    except ValueError as exc:
        raise TelegramDeliveryError("Telegram returned an invalid response.") from exc

    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise TelegramDeliveryError("Telegram did not confirm report delivery.")

import copy
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from analysis.indianapi import (
    IndianAPIError,
    fetch_most_active_data,
    fetch_stock_data,
    fetch_trending_data,
)
from config import settings

INDIA_TZ = ZoneInfo("Asia/Kolkata")
_latest_report: dict[str, Any] | None = None


class PremarketReportError(RuntimeError):
    pass


def _text(row: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        text = re.sub(r"[,\s₹%]", "", str(value))
        match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", text)
        return float(Decimal(match.group(0))) if match else None
    except (InvalidOperation, ValueError):
        return None


def _feed_records(
    source: str,
    payload: dict[str, Any] | list[dict[str, Any]],
) -> list[tuple[dict[str, Any], str]]:
    if source == "IndianAPI trending":
        trending = payload.get("trending_stocks") if isinstance(payload, dict) else None
        if not isinstance(trending, dict):
            raise IndianAPIError("Indian API returned invalid trending-stock groups.")
        records: list[tuple[dict[str, Any], str]] = []
        for key, label in (
            ("top_gainers", "trending gainers"),
            ("top_losers", "trending losers"),
        ):
            values = trending.get(key)
            if not isinstance(values, list):
                raise IndianAPIError("Indian API returned an invalid trending list.")
            records.extend(
                (item, f"{source} {label}")
                for item in values
                if isinstance(item, dict)
            )
        return records

    if isinstance(payload, list):
        return [
            (item, source)
            for item in payload
            if isinstance(item, dict)
        ]
    raise IndianAPIError(f"Indian API returned invalid data for {source}.")


def _candidate_from_row(
    row: dict[str, Any],
    source: str,
    default_exchange: str | None,
) -> dict[str, Any] | None:
    symbol = _text(
        row,
        "ticker_id",
        "tickerId",
        "ticker",
        "symbol",
        "exchangeCodeNsi",
        "exchangeCodeBse",
    )
    name = _text(row, "company_name", "companyName", "company", "name", "commonName")
    price = _number(row.get("price", row.get("currentPrice")))
    if not symbol or not name or price is None or price <= 0:
        return None

    exchange = _text(row, "exchange_type", "exchange") or default_exchange
    if not exchange:
        if symbol.endswith(".NS"):
            exchange = "NSE"
        elif symbol.endswith(".BO"):
            exchange = "BSE"
        else:
            exchange = "Exchange not specified"

    change = _number(row.get("percent_change", row.get("percentChange")))
    source_date = _text(row, "date", "dataTimestamp", "timestamp")
    source_time = _text(row, "time")
    if source_date and source_time:
        source_date = f"{source_date} {source_time}"

    return {
        "symbol": symbol,
        "company": name,
        "exchange": exchange,
        "price_inr": price,
        "change_percent": change,
        "volume": _number(row.get("volume")),
        "previous_session_signal": (
            "positive_momentum"
            if change is not None and change > 0
            else "negative_momentum"
            if change is not None and change < 0
            else "neutral_or_unavailable"
        ),
        "provider_rating": _text(row, "overall_rating", "overallRating"),
        "short_term_trend": _text(row, "short_term_trends", "shortTermTrends"),
        "long_term_trend": _text(row, "long_term_trends", "longTermTrends"),
        "source_as_of": source_date,
        "sources": [source],
        "recent_news": [],
        "has_corporate_action_data": False,
    }


async def fetch_trending_summary() -> dict[str, Any]:
    payload = await fetch_trending_data()
    trending = payload.get("trending_stocks")
    if not isinstance(trending, dict):
        raise IndianAPIError("Indian API returned invalid trending-stock groups.")

    groups: dict[str, list[dict[str, Any]]] = {}
    for key, label in (("top_gainers", "gainers"), ("top_losers", "losers")):
        rows = trending.get(key)
        if not isinstance(rows, list):
            raise IndianAPIError("Indian API returned an invalid trending list.")
        candidates = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            candidate = _candidate_from_row(
                row,
                f"IndianAPI trending {label}",
                None,
            )
            if candidate is not None:
                candidates.append(candidate)
        groups[label] = candidates[:10]

    return {
        "data_status": "provider_snapshot",
        "provider": "Indian API",
        "as_of": datetime.now(INDIA_TZ).isoformat(),
        "movement_basis": (
            "Provider-reported movement; this is a snapshot, not a live tick "
            "or a prediction."
        ),
        **groups,
    }


def _normalize_news(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    articles: list[dict[str, str]] = []
    for item in value[:3]:
        if not isinstance(item, dict):
            continue
        title = _text(item, "title", "headline", "newsTitle", "summary")
        if not title:
            continue
        article = {"title": title[:240]}
        source = _text(item, "source", "publisher", "publisherName")
        url = _text(item, "url", "link", "articleUrl")
        published = _text(item, "publishedAt", "date", "time")
        if source:
            article["source"] = source[:100]
        if url:
            article["url"] = url[:500]
        if published:
            article["published_at"] = published[:100]
        articles.append(article)
    return articles


async def build_premarket_report() -> dict[str, Any]:
    sources: list[tuple[str, str, Any]] = [
        ("IndianAPI trending", "trending", fetch_trending_data),
        ("NSE most-active", "NSE", lambda: fetch_most_active_data("NSE")),
        ("BSE most-active", "BSE", lambda: fetch_most_active_data("BSE")),
    ]
    warnings = [
        "Coverage is limited to IndianAPI trending and most-active candidates, not every NSE/BSE listing.",
        "Signals describe provider-reported movement and are not predictions or personalized investment recommendations.",
        "The 08:30 IST report is before market trading; prices and changes may describe the previous session.",
    ]
    candidates: dict[tuple[str, str], dict[str, Any]] = {}
    feed_successes = 0
    requests_made = 0

    for source, exchange, fetch in sources:
        requests_made += 1
        try:
            payload = await fetch()
            records = _feed_records(source, payload)
        except IndianAPIError as exc:
            warnings.append(f"{source} feed unavailable: {exc}")
            continue
        feed_successes += 1
        default_exchange = exchange if exchange in {"NSE", "BSE"} else None
        for row, record_source in records:
            candidate = _candidate_from_row(row, record_source, default_exchange)
            if candidate is None:
                continue
            if candidate["price_inr"] > settings.premarket_price_ceiling_inr:
                continue
            key = (candidate["exchange"], candidate["symbol"].upper())
            existing = candidates.get(key)
            if existing is None:
                candidates[key] = candidate
                continue
            if record_source not in existing["sources"]:
                existing["sources"].append(record_source)
            for field in (
                "change_percent",
                "volume",
                "provider_rating",
                "short_term_trend",
                "long_term_trend",
                "source_as_of",
            ):
                if existing[field] is None and candidate[field] is not None:
                    existing[field] = candidate[field]

    if feed_successes == 0:
        raise PremarketReportError(
            "No IndianAPI market feed was available; no pre-market report was generated."
        )

    ordered = sorted(
        candidates.values(),
        key=lambda item: (
            item["volume"] or 0,
            abs(item["change_percent"] or 0),
        ),
        reverse=True,
    )
    detail_limit = min(
        settings.premarket_max_stock_details,
        len(ordered),
    )
    for candidate in ordered[:detail_limit]:
        requests_made += 1
        try:
            detail = await fetch_stock_data(candidate["company"])
        except IndianAPIError as exc:
            warnings.append(
                f"News/details unavailable for {candidate['symbol']}: {exc}"
            )
            continue
        candidate["recent_news"] = _normalize_news(detail.get("recentNews"))
        candidate["has_corporate_action_data"] = bool(
            detail.get("stockCorporateActionData")
        )

    if len(ordered) > detail_limit and settings.premarket_max_stock_details > 0:
        warnings.append(
            f"News and corporate-action details were limited to {detail_limit} "
            "stocks to conserve Free-plan requests."
        )
    if not ordered:
        warnings.append(
            f"No candidates at or below INR {settings.premarket_price_ceiling_inr:,.0f} "
            "were present in the returned feeds."
        )

    positive = [
        item for item in ordered
        if item["previous_session_signal"] == "positive_momentum"
    ]
    negative = [
        item for item in ordered
        if item["previous_session_signal"] == "negative_momentum"
    ]
    neutral = [
        item for item in ordered
        if item["previous_session_signal"] == "neutral_or_unavailable"
    ]

    return {
        "title": "Pre-market low-price stock watchlist",
        "generated_at": datetime.now(INDIA_TZ).isoformat(),
        "data_status": "provider_snapshot",
        "provider": "Indian API",
        "coverage": "IndianAPI trending and NSE/BSE most-active feeds",
        "price_ceiling_inr": settings.premarket_price_ceiling_inr,
        "feed_success_count": feed_successes,
        "api_requests_used": requests_made,
        "candidate_count": len(ordered),
        "positive_previous_session_signals": positive,
        "negative_previous_session_signals": negative,
        "neutral_or_unavailable_signals": neutral,
        "warnings": warnings,
    }


def set_latest_premarket_report(report: dict[str, Any]) -> None:
    global _latest_report
    _latest_report = copy.deepcopy(report)


def get_latest_premarket_report() -> dict[str, Any] | None:
    return copy.deepcopy(_latest_report)

import asyncio
import secrets
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator

from agents.portfolio_agent import get_portfolio
from agents.report_agent import build_daily_report
from analysis.indianapi import IndianAPIError, IndianAPIStockNotFoundError, fetch_stock_data
from analysis.premarket import (
    PremarketReportError,
    build_premarket_report,
    get_latest_premarket_report,
    set_latest_premarket_report,
)
from analysis.premarket_scheduler import get_premarket_schedule_status
from broker.broker_factory import get_broker
from broker.market_stream import market_stream
from broker.zerodha import KiteAPIError, ZerodhaBroker
from config import settings
from database.connection import create_repository
from utils.security import verify_secret

router = APIRouter()
repository = create_repository()

PREMARKET_DASHBOARD = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Pre-market stock watchlist</title>
  <style>
    body { font: 16px system-ui, sans-serif; margin: 0; background: #f3f6fa; color: #172033; }
    main { max-width: 980px; margin: 32px auto; padding: 0 18px; }
    header, section, .warnings { background: white; border-radius: 12px; padding: 18px; margin: 14px 0; }
    h1 { margin: 0 0 8px; } h2 { font-size: 1.15rem; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
    article { border: 1px solid #dce3ed; border-radius: 10px; padding: 14px; }
    article h3 { margin: 0 0 8px; } p { margin: 6px 0; }
    .muted { color: #586579; } .positive { border-left: 5px solid #16834a; }
    .negative { border-left: 5px solid #c33b3b; } .neutral { border-left: 5px solid #a47713; }
    button { border: 0; border-radius: 8px; background: #174ea6; color: white; padding: 10px 16px; cursor: pointer; }
    button:disabled { opacity: .6; cursor: wait; }
    #message { margin-left: 10px; } li { margin: 6px 0; }
  </style>
</head>
<body>
<main>
  <header>
    <h1>Pre-market low-price stock watchlist</h1>
    <p class="muted">IndianAPI candidate feeds · price ceiling ₹500 · scheduled for weekdays at 08:30 IST.</p>
    <p class="muted">Signals describe provider-reported movement; they are not predictions or buy/sell instructions.</p>
    <p id="schedule" class="muted"></p>
    <button id="generate">Generate report now</button><span id="message" role="status"></span>
    <p id="generated" class="muted"></p>
    <p id="summary"></p>
  </header>
  <div id="sections"></div>
  <section class="warnings"><h2>Data notes and warnings</h2><ul id="warnings"></ul></section>
</main>
<script>
const message = document.getElementById("message");
function addText(parent, tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text || "";
  if (className) element.className = className;
  parent.appendChild(element);
  return element;
}
function renderCandidate(item, signal, container) {
  const card = document.createElement("article");
  card.className = signal;
  addText(card, "h3", `${item.company} (${item.symbol})`);
  const change = Number.isFinite(item.change_percent) ? `${item.change_percent.toFixed(2)}%` : "change unavailable";
  addText(card, "p", `${item.exchange} · ₹${Number(item.price_inr).toFixed(2)} · ${change} previous session`);
  addText(card, "p", `Provider trend: ${item.provider_rating || "not supplied"}`);
  addText(card, "p", `Short/long term: ${item.short_term_trend || "n/a"} / ${item.long_term_trend || "n/a"}`);
  if (item.source_as_of) addText(card, "p", `Provider timestamp: ${item.source_as_of}`, "muted");
  if (item.recent_news && item.recent_news.length) {
    addText(card, "strong", "Recent news");
    const list = document.createElement("ul");
    for (const article of item.recent_news) {
      const li = document.createElement("li");
      li.textContent = article.title;
      if (article.url && /^https?:\/\//i.test(article.url)) {
        const link = document.createElement("a");
        link.href = article.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = " Source";
        li.appendChild(link);
      }
      list.appendChild(li);
    }
    card.appendChild(list);
  }
  container.appendChild(card);
}
function renderReport(report) {
  document.getElementById("generated").textContent = `Generated: ${report.generated_at} · API calls used: ${report.api_requests_used}`;
  document.getElementById("summary").textContent = `${report.candidate_count} candidate(s) at or below ₹${report.price_ceiling_inr}. Coverage: ${report.coverage}.`;
  const root = document.getElementById("sections");
  root.replaceChildren();
  for (const [key, title, signal] of [
    ["positive_previous_session_signals", "Positive previous-session movement", "positive"],
    ["negative_previous_session_signals", "Negative previous-session movement", "negative"],
    ["neutral_or_unavailable_signals", "Neutral or unavailable movement", "neutral"]
  ]) {
    const section = document.createElement("section");
    addText(section, "h2", title);
    const grid = document.createElement("div");
    grid.className = "grid";
    const items = report[key] || [];
    if (!items.length) addText(grid, "p", "No candidates in this group.", "muted");
    for (const item of items) renderCandidate(item, signal, grid);
    section.appendChild(grid);
    root.appendChild(section);
  }
  const warnings = document.getElementById("warnings");
  warnings.replaceChildren();
  for (const warning of report.warnings || []) addText(warnings, "li", warning);
}
async function loadLatest() {
  message.textContent = "Loading report…";
  try {
    const response = await fetch("/market/premarket/latest");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load report.");
    if (data.available === false) {
      message.textContent = "No report yet. Generate one now or wait for the scheduled run.";
      return;
    }
    renderReport(data);
    message.textContent = "";
  } catch (error) {
    message.textContent = error.message;
  }
}
async function loadSchedule() {
  try {
    const response = await fetch("/market/premarket/status");
    const status = await response.json();
    const next = status.next_run_at ? ` Next run: ${status.next_run_at}.` : "";
    document.getElementById("schedule").textContent = status.running
      ? `Schedule active: ${status.schedule}.${next} Telegram configured: ${status.telegram_configured ? "yes" : "no"}.`
      : "Schedule is not running. Keep the local server active and check its configuration.";
  } catch {
    document.getElementById("schedule").textContent = "Could not read schedule status.";
  }
}
document.getElementById("generate").addEventListener("click", async () => {
  const button = document.getElementById("generate");
  button.disabled = true;
  message.textContent = "Generating (up to 6 IndianAPI requests)…";
  try {
    const response = await fetch("/market/premarket/generate", {method: "POST"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not generate report.");
    renderReport(data);
    message.textContent = "Report ready.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
loadLatest();
loadSchedule();
</script>
</body>
</html>"""


class QuoteStreamRequest(BaseModel):
    symbols: list[str] = Field(min_length=1, max_length=50)

    @field_validator("symbols")
    @classmethod
    def validate_symbols(cls, symbols: list[str]) -> list[str]:
        pattern = re.compile(r"[A-Za-z0-9 _&.-]+:[A-Za-z0-9 _&.-]+")
        if any(pattern.fullmatch(symbol) is None for symbol in symbols):
            raise ValueError("Use exchange-qualified symbols such as NSE:INFY.")
        if len(set(symbols)) != len(symbols):
            raise ValueError("Symbols must not contain duplicates.")
        return symbols


@router.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "mode": "mock" if settings.use_mock_broker else "configured",
        "market_data": "mock" if settings.mock_market_data else "not_configured",
        "database": "mongodb" if settings.mongodb_uri else "in_memory",
        "groq": "configured" if settings.groq_api_key else "not_configured",
        "indianapi": "configured" if settings.indian_stocks_api_key else "not_configured",
        "premarket_schedule": (
            "running"
            if get_premarket_schedule_status()["running"]
            else "disabled"
        ),
        "telegram": "configured" if settings.telegram_bot_token else "not_configured",
    }


@router.get("/market/report")
async def market_report() -> dict:
    report = await build_daily_report()
    repository.insert_one("daily_reports", report.model_dump(mode="json"))
    return report.model_dump(mode="json")


@router.get("/premarket", response_class=HTMLResponse)
async def premarket_dashboard() -> HTMLResponse:
    return HTMLResponse(PREMARKET_DASHBOARD)


@router.get("/market/premarket/latest")
async def latest_premarket_report() -> dict:
    report = get_latest_premarket_report()
    if report is None:
        return {
            "available": False,
            "message": "No pre-market report is available yet.",
        }
    return report


@router.get("/market/premarket/status")
async def premarket_schedule_status() -> dict[str, object]:
    return get_premarket_schedule_status()


@router.post("/market/premarket/generate")
async def generate_premarket_report() -> dict:
    try:
        report = await build_premarket_report()
    except PremarketReportError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    set_latest_premarket_report(report)
    return report


@router.get("/portfolio")
async def portfolio() -> dict:
    try:
        return await get_portfolio()
    except KiteAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Kite returned incomplete or invalid holding data.",
        ) from exc


@router.get("/portfolio/positions")
async def positions() -> dict:
    if settings.use_mock_broker:
        raise HTTPException(
            status_code=409,
            detail="Set USE_MOCK_BROKER=false to request Zerodha positions.",
        )
    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker):
        raise HTTPException(status_code=500, detail="Zerodha adapter is unavailable.")
    try:
        net_positions = await broker.fetch_positions()
    except KiteAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "data_status": "broker_snapshot",
        "position_type": "net",
        "positions": net_positions,
        "warning": "Positions are separate from delivery holdings.",
    }


@router.get("/broker/zerodha/login")
async def zerodha_login() -> RedirectResponse:
    if not settings.kite_api_key or not settings.kite_api_secret:
        raise HTTPException(status_code=503, detail="Kite API credentials are not configured.")
    if settings.use_mock_broker:
        raise HTTPException(
            status_code=409,
            detail="Set USE_MOCK_BROKER=false in .env before starting Kite authorization.",
        )

    callback = urlparse(settings.kite_redirect_url)
    if callback.path != "/broker/zerodha/callback":
        raise HTTPException(
            status_code=500,
            detail="KITE_REDIRECT_URL must end in /broker/zerodha/callback.",
        )

    state = secrets.token_urlsafe(32)
    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker):
        raise HTTPException(status_code=500, detail="Zerodha adapter is unavailable.")

    response = RedirectResponse(broker.create_login_url(state), status_code=302)
    response.set_cookie(
        key="kite_oauth_state",
        value=state,
        max_age=600,
        httponly=True,
        secure=settings.kite_redirect_url.startswith("https://"),
        samesite="lax",
    )
    return response


@router.get("/broker/zerodha/callback")
async def zerodha_callback(
    request: Request,
    status: str = "",
    request_token: str = "",
    state: str = "",
) -> dict:
    expected_state = request.cookies.get("kite_oauth_state", "")
    if not verify_secret(state, expected_state):
        raise HTTPException(status_code=400, detail="Invalid or expired Kite login state.")
    if status != "success" or not request_token:
        raise HTTPException(status_code=400, detail="Kite login was not completed.")

    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker):
        raise HTTPException(status_code=500, detail="Zerodha adapter is unavailable.")
    try:
        await broker.authenticate(request_token)
        await broker.fetch_profile()
    except KiteAPIError as exc:
        await broker.disconnect()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "connected": True,
        "message": "Zerodha connected for read-only portfolio and market data access.",
        "token_storage": broker.token_storage,
    }


@router.get("/broker/zerodha/status")
async def zerodha_status() -> dict:
    broker = get_broker(use_mock=False)
    if isinstance(broker, ZerodhaBroker):
        try:
            await broker.restore_session()
        except KiteAPIError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "connected": isinstance(broker, ZerodhaBroker) and broker.is_authenticated,
        "token_storage": broker.token_storage if isinstance(broker, ZerodhaBroker) else "none",
    }


@router.delete("/broker/zerodha")
async def zerodha_disconnect() -> dict:
    broker = get_broker(use_mock=False)
    if isinstance(broker, ZerodhaBroker):
        market_stream.stop()
        try:
            await broker.disconnect()
        except KiteAPIError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"connected": False}


@router.get("/market/quotes")
async def market_quotes(
    symbols: list[str] = Query(..., min_length=1, max_length=50),
) -> dict:
    if settings.use_mock_broker or settings.mock_market_data:
        raise HTTPException(
            status_code=409,
            detail=(
                "Set USE_MOCK_BROKER=false and MOCK_MARKET_DATA=false "
                "to request Zerodha market quotes."
            ),
        )
    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker):
        raise HTTPException(status_code=500, detail="Zerodha adapter is unavailable.")
    try:
        quotes = await broker.fetch_quotes(symbols)
    except KiteAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"data_status": "broker_snapshot", "quotes": quotes}


@router.get("/market/indianapi/stock")
async def indianapi_stock(
    name: str = Query(..., min_length=1, max_length=100),
) -> dict:
    stock_name = name.strip()
    if not stock_name:
        raise HTTPException(status_code=422, detail="Provide a stock name.")
    try:
        stock = await fetch_stock_data(stock_name)
    except IndianAPIStockNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IndianAPIError as exc:
        status_code = 503 if not settings.indian_stocks_api_key else 502
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return {
        "data_status": "provider_snapshot",
        "provider": "Indian API",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "stock": stock,
    }


@router.post("/market/stream/start")
async def start_market_stream(body: QuoteStreamRequest) -> dict:
    if settings.use_mock_broker or settings.mock_market_data:
        raise HTTPException(
            status_code=409,
            detail="Set USE_MOCK_BROKER=false and MOCK_MARKET_DATA=false to start live streaming.",
        )
    broker = get_broker(use_mock=False)
    if not isinstance(broker, ZerodhaBroker):
        raise HTTPException(status_code=500, detail="Zerodha adapter is unavailable.")
    try:
        await broker.restore_session()
        return await market_stream.start(broker, body.symbols)
    except KiteAPIError as exc:
        market_stream.set_error(str(exc))
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/market/stream")
async def market_stream_status() -> dict:
    return market_stream.snapshot()


@router.post("/market/stream/stop")
async def stop_market_stream() -> dict:
    return market_stream.stop()


@router.websocket("/market/stream/ws")
async def market_stream_websocket(websocket: WebSocket) -> None:
    if settings.use_mock_broker or settings.mock_market_data:
        await websocket.close(code=1008, reason="Live streaming is disabled in mock mode.")
        return
    await websocket.accept()
    try:
        while True:
            await websocket.send_json(market_stream.snapshot())
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        return


@router.post("/telegram/webhook")
async def telegram_webhook(request: Request) -> dict:
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if settings.telegram_bot_token and not verify_secret(secret, settings.telegram_bot_token):
        raise HTTPException(status_code=403, detail="Invalid Telegram webhook secret")
    payload = await request.json()
    return {"received": True, "update_id": payload.get("update_id")}

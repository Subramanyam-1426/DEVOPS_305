import asyncio
from collections.abc import Callable
from typing import Any

import pytest
import httpx
from fastapi.testclient import TestClient

from app import app
from agents.portfolio_agent import get_mock_portfolio
from agents.report_agent import build_daily_report
from api import routes
from config import settings
from database.connection import InMemoryRepository


client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_local_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "mongodb_uri", "")
    monkeypatch.setattr(settings, "use_mock_broker", True)
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "indian_stocks_api_key", "")
    monkeypatch.setattr(routes, "repository", InMemoryRepository())


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mode"] == "mock"
    assert payload["database"] == "in_memory"


def test_report_endpoint_labels_mock_data() -> None:
    response = client.get("/market/report")
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_status"] == "mock"
    assert payload["market_overview"]
    assert all(
        item["data_status"] == "mock"
        for item in payload["market_overview"]
    )
    assert "mock" in " ".join(payload["warnings"]).lower()


def test_portfolio_calculates_mock_profit_loss() -> None:
    response = client.get("/portfolio")
    assert response.status_code == 200
    payload = response.json()

    assert payload["data_status"] == "mock"
    assert payload["investment_value"] == 55600.0
    assert payload["current_value"] == 55950.0
    assert payload["profit_loss"] == 350.0


def test_report_builder_has_no_external_dependency() -> None:
    report = asyncio.run(build_daily_report())
    assert report.data_status == "mock"
    assert report.summary
    assert report.warnings


def test_mock_portfolio_is_delivery_holdings_not_positions() -> None:
    portfolio = asyncio.run(get_mock_portfolio())
    assert portfolio["holdings"]
    assert all(holding["quantity"] > 0 for holding in portfolio["holdings"])


def test_zerodha_login_rejects_mock_mode() -> None:
    response = client.get("/broker/zerodha/login")
    assert response.status_code == 409
    assert "USE_MOCK_BROKER=false" in response.json()["detail"]


def test_zerodha_quotes_stay_disabled_in_mock_market_mode() -> None:
    response = client.get(
        "/market/quotes",
        params=[("symbols", "NSE:INFY")],
    )
    assert response.status_code == 409
    assert "MOCK_MARKET_DATA=false" in response.json()["detail"]


def test_indianapi_stock_endpoint_uses_key_without_returning_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import analysis.indianapi as indianapi_module

    monkeypatch.setattr(settings, "indian_stocks_api_key", "test-indianapi-key")
    captured: dict[str, Any] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "companyName": "Infosys Limited",
                "currentPrice": {"NSE": 1500.0, "BSE": 1501.0},
            }

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def get(self, url: str, **kwargs: Any) -> FakeResponse:
            captured.update({"url": url, **kwargs})
            return FakeResponse()

    monkeypatch.setattr(
        indianapi_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    response = client.get("/market/indianapi/stock", params={"name": "Infosys"})

    assert response.status_code == 200
    assert captured["url"] == "https://stock.indianapi.in/stock"
    assert captured["headers"] == {"X-Api-Key": "test-indianapi-key"}
    assert captured["params"] == {"name": "Infosys"}
    assert response.json()["data_status"] == "provider_snapshot"
    assert response.json()["stock"]["currentPrice"]["NSE"] == 1500.0
    assert "test-indianapi-key" not in response.text


def test_indianapi_key_reads_existing_env_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from config import Settings

    monkeypatch.setenv("INDIANSTOCKSPIKEY", "test-indianapi-key")
    test_settings = Settings(_env_file=None)
    assert test_settings.indian_stocks_api_key == "test-indianapi-key"


def test_openai_config_reads_environment_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from config import Settings

    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    test_settings = Settings(_env_file=None)

    assert test_settings.openai_api_key == "test-openai-key"
    assert test_settings.openai_model == "test-model"


def test_indianapi_stock_not_found_is_not_returned_as_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import analysis.indianapi as indianapi_module

    monkeypatch.setattr(settings, "indian_stocks_api_key", "test-indianapi-key")

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, str]:
            return {"error": "Stock not found"}

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def get(self, *_: object, **__: Any) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(
        indianapi_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    response = client.get("/market/indianapi/stock", params={"name": "unknown"})

    assert response.status_code == 404
    assert "could not find" in response.json()["detail"]


def test_premarket_report_filters_and_groups_provider_candidates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import analysis.premarket as premarket_module

    monkeypatch.setattr(settings, "premarket_price_ceiling_inr", 500.0)
    monkeypatch.setattr(settings, "premarket_max_stock_details", 1)
    fetched_details: list[str] = []

    async def fake_trending() -> dict[str, Any]:
        return {
            "trending_stocks": {
                "top_gainers": [
                    {
                        "ticker_id": "VMART",
                        "company_name": "V-Mart Retail",
                        "price": "480.00",
                        "percent_change": "2.0",
                        "volume": "1000",
                        "exchange_type": "NSE",
                        "date": "2026-12-08",
                    },
                    {
                        "ticker_id": "EXPENSIVE",
                        "company_name": "Expensive Ltd",
                        "price": "900.00",
                        "percent_change": "5.0",
                    },
                ],
                "top_losers": [
                    {
                        "ticker_id": "LOWER",
                        "company_name": "Lower Ltd",
                        "price": "200.00",
                        "percent_change": "-1.5",
                    }
                ],
            }
        }

    async def fake_active(exchange: str) -> list[dict[str, Any]]:
        return [
            {
                "ticker": "VMART",
                "company": "V-Mart Retail",
                "price": "480.00",
                "percent_change": "2.0",
                "volume": "1000",
            }
        ] if exchange == "NSE" else []

    async def fake_stock(name: str) -> dict[str, Any]:
        fetched_details.append(name)
        return {
            "recentNews": [
                {"title": "Company update", "source": "Provider News"}
            ],
            "stockCorporateActionData": {"actions": []},
        }

    monkeypatch.setattr(premarket_module, "fetch_trending_data", fake_trending)
    monkeypatch.setattr(premarket_module, "fetch_most_active_data", fake_active)
    monkeypatch.setattr(premarket_module, "fetch_stock_data", fake_stock)

    report = asyncio.run(premarket_module.build_premarket_report())

    assert report["candidate_count"] == 2
    assert report["api_requests_used"] == 4
    assert report["positive_previous_session_signals"][0]["symbol"] == "VMART"
    assert report["positive_previous_session_signals"][0]["recent_news"][0]["title"] == "Company update"
    assert report["negative_previous_session_signals"][0]["symbol"] == "LOWER"
    assert fetched_details == ["V-Mart Retail"]
    assert any("not every NSE/BSE listing" in warning for warning in report["warnings"])


def test_premarket_dashboard_and_no_report_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(routes, "get_latest_premarket_report", lambda: None)
    monkeypatch.setattr(
        routes,
        "get_premarket_schedule_status",
        lambda: {
            "enabled": True,
            "running": True,
            "schedule": "weekdays 08:30 IST",
            "next_run_at": "2026-12-09T08:30:00+05:30",
            "telegram_configured": True,
        },
    )

    dashboard = client.get("/premarket")
    latest = client.get("/market/premarket/latest")
    schedule = client.get("/market/premarket/status")

    assert dashboard.status_code == 200
    assert "Pre-market low-price stock watchlist" in dashboard.text
    assert latest.status_code == 200
    assert latest.json()["available"] is False
    assert schedule.json()["running"] is True


def test_scheduled_premarket_job_sends_and_caches_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import analysis.premarket_scheduler as scheduler_module
    import analysis.premarket as premarket_module

    sent: list[dict[str, Any]] = []
    report = {
        "title": "Pre-market low-price stock watchlist",
        "generated_at": "2026-12-09T08:30:00+05:30",
        "warnings": [],
    }

    async def fake_build() -> dict[str, Any]:
        return report.copy()

    async def fake_send(value: dict[str, Any]) -> None:
        sent.append(value.copy())

    monkeypatch.setattr(scheduler_module, "build_premarket_report", fake_build)
    monkeypatch.setattr(scheduler_module, "send_premarket_message", fake_send)

    asyncio.run(scheduler_module.run_scheduled_premarket_report())
    latest = premarket_module.get_latest_premarket_report()

    assert sent[0]["telegram_delivery"] == "pending"
    assert latest is not None
    assert latest["telegram_delivery"] == "sent"


def test_telegram_recognizes_low_price_tomorrow_question() -> None:
    from notifications.telegram_bot import is_premarket_question

    assert is_premarket_question(
        "Tomorrow which stocks are showing less price?"
    )
    assert not is_premarket_question("Which stocks are falling right now?")
    assert not is_premarket_question("Hello, good morning")


def test_telegram_premarket_question_reads_latest_local_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import notifications.telegram_bot as telegram_module

    monkeypatch.setattr(settings, "telegram_chat_id", "123")
    replies: list[str] = []
    report = {
        "title": "Pre-market low-price stock watchlist",
        "generated_at": "2026-12-09T08:30:00+05:30",
        "price_ceiling_inr": 500.0,
        "candidate_count": 1,
        "coverage": "IndianAPI feeds",
        "positive_previous_session_signals": [
            {
                "company": "V-Mart Retail",
                "symbol": "VMART",
                "exchange": "NSE",
                "price_inr": 480.0,
                "change_percent": 1.2,
                "provider_rating": None,
                "recent_news": [],
            }
        ],
        "negative_previous_session_signals": [],
        "neutral_or_unavailable_signals": [],
        "warnings": [],
    }

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return report

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def get(self, url: str) -> FakeResponse:
            assert url == "http://127.0.0.1:8000/market/premarket/latest"
            return FakeResponse()

    class FakeMessage:
        text = "Which stocks tomorrow show less price?"

        async def reply_text(self, text: str) -> None:
            replies.append(text)

    class FakeChat:
        id = 123

    class FakeUpdate:
        effective_chat = FakeChat()
        message = FakeMessage()

    monkeypatch.setattr(
        telegram_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    asyncio.run(telegram_module.text_message(FakeUpdate(), None))

    assert len(replies) == 1
    assert "V-Mart Retail (VMART, NSE)" in replies[0]
    assert "1.20% previous session" in replies[0]


def test_telegram_routes_normal_text_to_assistant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import notifications.telegram_bot as telegram_module

    monkeypatch.setattr(settings, "telegram_chat_id", "123")
    received: list[str] = []
    replies: list[str] = []

    async def fake_answer(text: str) -> str:
        received.append(text)
        return "Good morning! What stock can I check?"

    class FakeMessage:
        text = "Good morning"

        async def reply_text(self, text: str) -> None:
            replies.append(text)

    class FakeChat:
        id = 123

    class FakeUpdate:
        effective_chat = FakeChat()
        message = FakeMessage()

    monkeypatch.setattr(
        telegram_module,
        "answer_telegram_message",
        fake_answer,
    )
    asyncio.run(telegram_module.text_message(FakeUpdate(), None))

    assert received == ["Good morning"]
    assert replies == ["Good morning! What stock can I check?"]


def test_telegram_assistant_answers_greeting_with_openai(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agents.telegram_assistant as assistant_module

    monkeypatch.setattr(settings, "openai_api_key", "test-openai-key")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    bodies: list[dict[str, Any]] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "id": "resp_greeting",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "Good morning! How can I help with stocks?",
                            }
                        ],
                    }
                ],
            }

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str],
            json: dict[str, Any],
        ) -> FakeResponse:
            assert url == assistant_module.OPENAI_RESPONSES_URL
            assert headers["Authorization"] == "Bearer test-openai-key"
            bodies.append(json)
            return FakeResponse()

    monkeypatch.setattr(
        assistant_module.httpx,
        "AsyncClient",
        lambda **_: FakeClient(),
    )
    answer = asyncio.run(
        assistant_module.answer_telegram_message("Good morning")
    )

    assert answer == "Good morning! How can I help with stocks?"
    assert bodies[0]["input"] == [{"role": "user", "content": "Good morning"}]


def test_telegram_assistant_fetches_quote_and_grounds_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agents.telegram_assistant as assistant_module

    monkeypatch.setattr(settings, "openai_api_key", "test-openai-key")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    fetched: list[str] = []
    bodies: list[dict[str, Any]] = []

    async def fake_fetch_stock_data(name: str) -> dict[str, Any]:
        fetched.append(name)
        return {
            "companyName": "Infosys",
            "currentPrice": {"NSE": 1500.0},
            "percentChange": 2.1,
            "recentNews": [{"title": "not included in quote context"}],
        }

    responses = [
        {
            "id": "resp_tool",
            "output": [
                {
                    "type": "function_call",
                    "call_id": "call_quote",
                    "name": "get_stock_snapshot",
                    "arguments": '{"stock_name":"Infosys"}',
                }
            ],
        },
        {
            "id": "resp_answer",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "Infosys is INR 1,500 on the provider snapshot.",
                        }
                    ],
                }
            ],
        },
    ]

    class FakeResponse:
        def __init__(self, payload: dict[str, Any]) -> None:
            self.payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return self.payload

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str],
            json: dict[str, Any],
        ) -> FakeResponse:
            assert url == assistant_module.OPENAI_RESPONSES_URL
            assert headers["Authorization"] == "Bearer test-openai-key"
            bodies.append(json)
            return FakeResponse(responses[len(bodies) - 1])

    monkeypatch.setattr(assistant_module, "fetch_stock_data", fake_fetch_stock_data)
    monkeypatch.setattr(
        assistant_module.httpx,
        "AsyncClient",
        lambda **_: FakeClient(),
    )
    answer = asyncio.run(
        assistant_module.answer_telegram_message("What is Infosys price?")
    )

    assert fetched == ["Infosys"]
    assert "INR 1,500" in answer
    assert bodies[1]["previous_response_id"] == "resp_tool"
    quote_output = bodies[1]["input"][0]["output"]
    assert '"currentPrice": {"NSE": 1500.0}' in quote_output
    assert "not included in quote context" not in quote_output


def test_telegram_assistant_does_not_send_portfolio_unless_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agents.telegram_assistant as assistant_module

    monkeypatch.setattr(settings, "openai_api_key", "test-openai-key")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    responses = [
        {
            "id": "resp_tool",
            "output": [
                {
                    "type": "function_call",
                    "call_id": "call_portfolio",
                    "name": "get_portfolio_summary",
                    "arguments": "{}",
                }
            ],
        },
        {
            "id": "resp_answer",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "Hello! I can help with stock questions.",
                        }
                    ],
                }
            ],
        },
    ]
    bodies: list[dict[str, Any]] = []
    portfolio_calls = 0

    async def forbidden_portfolio_call() -> dict[str, Any]:
        nonlocal portfolio_calls
        portfolio_calls += 1
        raise AssertionError("Portfolio should not be fetched for a greeting.")

    class FakeResponse:
        def __init__(self, payload: dict[str, Any]) -> None:
            self.payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return self.payload

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str],
            json: dict[str, Any],
        ) -> FakeResponse:
            assert url == assistant_module.OPENAI_RESPONSES_URL
            assert headers["Authorization"] == "Bearer test-openai-key"
            bodies.append(json)
            return FakeResponse(responses[len(bodies) - 1])

    monkeypatch.setattr(assistant_module, "get_portfolio", forbidden_portfolio_call)
    monkeypatch.setattr(
        assistant_module.httpx,
        "AsyncClient",
        lambda **_: FakeClient(),
    )
    answer = asyncio.run(
        assistant_module.answer_telegram_message("Good morning")
    )

    assert "Hello" in answer
    assert portfolio_calls == 0
    assert "explicitly asks" in bodies[1]["input"][0]["output"]


def test_fetch_trending_summary_normalizes_gainers_and_losers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import analysis.premarket as premarket_module

    async def fake_fetch_trending_data() -> dict[str, Any]:
        return {
            "trending_stocks": {
                "top_gainers": [
                    {
                        "ticker_id": "GAIN.NS",
                        "company_name": "Gainer Ltd",
                        "price": "120.50",
                        "percent_change": "3.2",
                    }
                ],
                "top_losers": [
                    {
                        "ticker_id": "FALL.NS",
                        "company_name": "Faller Ltd",
                        "price": "95.25",
                        "percent_change": "-2.4",
                    }
                ],
            }
        }

    monkeypatch.setattr(
        premarket_module,
        "fetch_trending_data",
        fake_fetch_trending_data,
    )
    summary = asyncio.run(premarket_module.fetch_trending_summary())

    assert summary["data_status"] == "provider_snapshot"
    assert summary["gainers"][0]["company"] == "Gainer Ltd"
    assert summary["losers"][0]["change_percent"] == -2.4


def test_zerodha_login_redirects_with_callback_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setattr(settings, "use_mock_broker", False)
    monkeypatch.setattr(settings, "kite_api_key", "test-api-key")
    monkeypatch.setattr(settings, "kite_api_secret", "test-api-secret")
    response = client.get("/broker/zerodha/login", follow_redirects=False)

    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    query = parse_qs(location.query)
    assert location.netloc == "kite.zerodha.com"
    assert query["api_key"] == ["test-api-key"]
    assert "state=" in query["redirect_params"][0]
    assert response.cookies.get("kite_oauth_state")


def test_zerodha_callback_rejects_invalid_state() -> None:
    response = client.get(
        "/broker/zerodha/callback",
        params={"status": "success", "request_token": "not-a-real-token", "state": "bad"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired Kite login state."


def test_zerodha_callback_exchanges_token_without_returning_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from broker.zerodha import ZerodhaBroker

    monkeypatch.setattr(settings, "use_mock_broker", False)
    broker = routes.get_broker(use_mock=False)
    assert isinstance(broker, ZerodhaBroker)
    monkeypatch.setattr(broker, "_access_token", None)
    captured: dict[str, str] = {}

    async def fake_authenticate(request_token: str) -> dict[str, bool]:
        captured["request_token"] = request_token
        broker._access_token = "sensitive-access-token"
        return {"authenticated": True}

    async def fake_profile() -> dict:
        return {
            "status": "success",
            "data": {"user_name": "Authorized Investor"},
        }

    monkeypatch.setattr(broker, "authenticate", fake_authenticate)
    monkeypatch.setattr(broker, "fetch_profile", fake_profile)
    client.cookies.set("kite_oauth_state", "test-state")
    response = client.get(
        "/broker/zerodha/callback",
        params={
            "status": "success",
            "request_token": "temporary-request-token",
            "state": "test-state",
        },
    )
    client.cookies.clear()

    assert response.status_code == 200
    assert response.json()["connected"] is True
    assert "sensitive-access-token" not in response.text
    assert captured["request_token"] == "temporary-request-token"


def test_real_portfolio_uses_broker_holdings_when_mock_is_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from broker.zerodha import ZerodhaBroker

    monkeypatch.setattr(settings, "use_mock_broker", False)
    broker = routes.get_broker(use_mock=False)
    assert isinstance(broker, ZerodhaBroker)
    monkeypatch.setattr(broker, "_access_token", "test-access-token")

    async def fake_holdings() -> list[dict]:
        return [
            {
                "tradingsymbol": "INFY",
                "exchange": "NSE",
                "quantity": 2,
                "average_price": 100.0,
                "last_price": 110.0,
            }
        ]

    monkeypatch.setattr(broker, "fetch_holdings", fake_holdings)
    response = client.get("/portfolio")

    assert response.status_code == 200
    payload = response.json()
    assert payload["data_status"] == "broker_snapshot"
    assert payload["investment_value"] == 200.0
    assert payload["current_value"] == 220.0
    assert payload["profit_loss"] == 20.0


def test_positions_endpoint_keeps_net_positions_separate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from broker.zerodha import ZerodhaBroker

    monkeypatch.setattr(settings, "use_mock_broker", False)
    broker = routes.get_broker(use_mock=False)
    assert isinstance(broker, ZerodhaBroker)
    monkeypatch.setattr(broker, "_access_token", "test-access-token")

    async def fake_positions() -> list[dict]:
        return [{"tradingsymbol": "INFY", "quantity": 1, "product": "MIS"}]

    monkeypatch.setattr(broker, "fetch_positions", fake_positions)
    response = client.get("/portfolio/positions")

    assert response.status_code == 200
    payload = response.json()
    assert payload["position_type"] == "net"
    assert payload["positions"][0]["product"] == "MIS"
    assert "separate from delivery holdings" in payload["warning"]


def test_market_stream_tracks_quotes_from_sdk_callbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from broker.market_stream import KiteMarketStream
    from broker.zerodha import ZerodhaBroker

    broker = ZerodhaBroker()
    stream = KiteMarketStream()

    class FakeTicker:
        MODE_QUOTE = "quote"

        def __init__(self) -> None:
            self.on_connect: Callable[[Any, Any], None] | None = None
            self.on_ticks: Callable[[Any, list[dict[str, Any]]], None] | None = None
            self.on_close: Callable[[Any, int, str], None] | None = None
            self.on_error: Callable[[Any, int, str], None] | None = None
            self.subscribed: list[int] = []
            self.mode: str | None = None

        def connect(self, threaded: bool = False) -> None:
            assert threaded

        def subscribe(self, tokens: list[int]) -> None:
            self.subscribed = tokens

        def set_mode(self, mode: str, _tokens: list[int]) -> None:
            self.mode = mode

        def close(self) -> None:
            return None

    ticker = FakeTicker()

    async def fake_quotes(_symbols: list[str]) -> dict:
        return {"NSE:INFY": {"instrument_token": 123}}

    monkeypatch.setattr(broker, "fetch_quotes", fake_quotes)
    monkeypatch.setattr(broker, "create_ticker", lambda: ticker)
    result = asyncio.run(stream.start(broker, ["NSE:INFY"]))
    assert ticker.on_connect is not None
    assert ticker.on_ticks is not None
    ticker.on_connect(ticker, {})
    ticker.on_ticks(
        ticker,
        [{"instrument_token": 123, "last_price": 1500.0, "last_trade_time": "12:00"}],
    )
    snapshot = stream.snapshot()

    assert result["status"] == "connecting"
    assert ticker.subscribed == [123]
    assert ticker.mode == "quote"
    assert snapshot["status"] == "connected"
    assert snapshot["quotes"]["NSE:INFY"]["last_price"] == 1500.0
    stream.stop()


def test_token_encryption_is_reversible_and_not_plaintext() -> None:
    from database.token_store import _cipher_for_secret

    cipher = _cipher_for_secret("test-api-secret")
    encrypted = cipher.encrypt(b"test-access-token")
    assert encrypted != b"test-access-token"
    assert cipher.decrypt(encrypted) == b"test-access-token"


def test_kite_permission_403_does_not_delete_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import broker.zerodha as zerodha_module
    from broker.zerodha import KiteAPIError, ZerodhaBroker

    broker = ZerodhaBroker()
    monkeypatch.setattr(broker, "_access_token", "test-access-token")
    monkeypatch.setattr(zerodha_module.settings, "kite_api_key", "test-api-key")
    response = httpx.Response(
        403,
        json={
            "status": "error",
            "error_type": "PermissionException",
            "message": "Insufficient permission for that call: test-api-key:test-access-token",
        },
        request=httpx.Request("GET", "https://api.kite.trade/quote"),
    )

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def request(self, *args: object, **kwargs: object) -> httpx.Response:
            return response

    monkeypatch.setattr(
        zerodha_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    with pytest.raises(KiteAPIError, match="Insufficient permission") as error:
        asyncio.run(broker.fetch_quotes(["NSE:INFY"]))
    assert "test-api-key" not in str(error.value)
    assert "test-access-token" not in str(error.value)
    assert broker.is_authenticated


def test_kite_token_exception_clears_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import broker.zerodha as zerodha_module
    from broker.zerodha import KiteAPIError, ZerodhaBroker

    broker = ZerodhaBroker()
    monkeypatch.setattr(broker, "_access_token", "test-access-token")
    response = httpx.Response(
        403,
        json={"status": "error", "error_type": "TokenException"},
        request=httpx.Request("GET", "https://api.kite.trade/portfolio/holdings"),
    )

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def request(self, *args: object, **kwargs: object) -> httpx.Response:
            return response

    monkeypatch.setattr(
        zerodha_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    with pytest.raises(KiteAPIError, match="authorization expired"):
        asyncio.run(broker.fetch_holdings())
    assert not broker.is_authenticated


def test_encrypted_token_store_round_trip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import database.token_store as token_store_module

    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://test")
    monkeypatch.setattr(settings, "mongodb_database", "test_database")
    monkeypatch.setattr(settings, "kite_api_secret", "test-api-secret")
    stored: dict = {}

    class FakeCollection:
        def replace_one(self, query: dict, document: dict, upsert: bool) -> None:
            stored.update(document)

        def find_one(self, query: dict, projection: dict) -> dict | None:
            return dict(stored) if stored else None

        def delete_one(self, query: dict) -> None:
            stored.clear()

    class FakeDatabase:
        def __getitem__(self, collection_name: str) -> FakeCollection:
            return collection

    class FakeMongoClient:
        def __init__(self, uri: str, serverSelectionTimeoutMS: int) -> None:
            assert uri == "mongodb://test"

        def __getitem__(self, database_name: str) -> FakeDatabase:
            assert database_name == "test_database"
            return FakeDatabase()

    collection = FakeCollection()
    monkeypatch.setattr(token_store_module, "MongoClient", FakeMongoClient)
    store = token_store_module.EncryptedMongoTokenStore()
    store.save("sensitive-access-token")

    assert stored["access_token_encrypted"] != "sensitive-access-token"
    assert store.load() == "sensitive-access-token"
    store.delete()
    assert store.load() is None


def test_kite_token_exchange_uses_official_checksum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import hashlib

    import broker.zerodha as zerodha_module
    from broker.zerodha import ZerodhaBroker

    monkeypatch.setattr(settings, "kite_api_key", "test-api-key")
    monkeypatch.setattr(settings, "kite_api_secret", "test-api-secret")
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"status": "success", "data": {"access_token": "test-access-token"}}

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def post(self, url: str, headers: dict, data: dict) -> FakeResponse:
            captured.update({"url": url, "headers": headers, "data": data})
            return FakeResponse()

    monkeypatch.setattr(
        zerodha_module.httpx, "AsyncClient", lambda **_: FakeClient()
    )
    broker = ZerodhaBroker()
    result = asyncio.run(broker.authenticate("test-request-token"))

    expected_checksum = hashlib.sha256(
        b"test-api-keytest-request-tokentest-api-secret"
    ).hexdigest()
    assert result == {"authenticated": True}
    assert captured["url"] == "https://api.kite.trade/session/token"
    assert captured["data"]["checksum"] == expected_checksum
    assert captured["data"]["request_token"] == "test-request-token"
    assert broker.is_authenticated

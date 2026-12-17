# PROJECT: PERSONAL AI STOCK MARKET INTELLIGENCE & PORTFOLIO MONITORING AGENT

## 1. PROJECT OVERVIEW

Build a production-oriented, intelligent, multi-agent AI Stock Market Assistant designed for an individual Indian stock market investor.

The system will act as a personal stock market research assistant for the user (my father).

The user should be able to securely connect his existing Indian stock brokerage account and allow the AI system to monitor his actual stock holdings, analyse market conditions, identify potential rising and falling stocks, detect unusual price movements, analyse financial news, calculate portfolio profit/loss, and receive automated notifications through Telegram.

The application must work automatically every trading day without requiring manual execution.

Primary market: Indian Stock Market (NSE and BSE).

Primary objective:

Provide reliable, data-driven market intelligence and personalized portfolio monitoring, helping the investor understand what is happening in the market and what is happening to the stocks he owns.

IMPORTANT:
- This is an analytical and monitoring assistant.
- Never guarantee stock price predictions.
- Never execute buy or sell orders automatically.
- Never request brokerage passwords, OTPs or PINs.
- Use official broker authorization and supported APIs.
- Clearly distinguish live, delayed and historical market data.
- Show uncertainty and data timestamps for predictions.

---

## 2. TECHNOLOGY STACK

Backend:
- Python 3.11+
- FastAPI
- LangGraph
- Pydantic

AI:
- Groq API
- Configurable LLM model
- Structured JSON responses
- Multi-agent orchestration

Financial data:
- Broker-supported market data APIs
- Zerodha Kite Connect integration
- Upstox API integration
- Angel One SmartAPI integration where supported
- Groww API integration where supported
- Yahoo Finance/yfinance for supplementary historical research, subject to data limitations and usage terms
- Official exchange and company announcements where accessible

Data processing:
- Pandas
- NumPy
- TA-Lib or a suitable technical indicator library
- Scikit-learn for ML models

Database:
- MongoDB Atlas
- MongoDB database for users, holdings, watchlists, alerts, reports and prediction history

Notifications:
- Telegram Bot API
- WhatsApp Business Cloud API (optional second phase)
- Email notifications (optional)

Frontend:
- Streamlit for the initial dashboard
- Responsive design
- Modern financial dashboard interface

Automation:
- APScheduler for scheduled tasks
- WebSocket connections for broker-supported market streaming
- Background workers for continuous monitoring

Deployment:
- Cloud-hosted backend
- Secure environment variables
- HTTPS
- Logging and monitoring

---

## 3. MULTI-AGENT ARCHITECTURE

Implement the system using LangGraph.

Create the following specialized agents.

### AGENT 1: MARKET RESEARCH AGENT

Responsibilities:

1. Analyse NIFTY 50.
2. Analyse SENSEX.
3. Analyse BANK NIFTY.
4. Monitor GIFT NIFTY when reliable data is available.
5. Analyse US market performance.
6. Analyse Asian market performance.
7. Monitor FII and DII activity.
8. Monitor crude oil and gold.
9. Monitor USD/INR.
10. Identify important economic events and RBI announcements.

Output:
- Overall market outlook.
- Bullish/bearish/neutral market classification.
- Important support and resistance levels.
- Positive market factors.
- Negative market factors.
- Important upcoming events.
- Source links and timestamps.

Do not fabricate missing data.

### AGENT 2: FINANCIAL NEWS ANALYSIS AGENT

Responsibilities:

1. Collect financial news from reliable sources.
2. Analyse company-specific announcements.
3. Monitor earnings announcements.
4. Detect mergers and acquisitions.
5. Analyse government policy changes.
6. Monitor RBI and SEBI announcements.
7. Identify important sector developments.
8. Detect negative news affecting portfolio companies.

Classify each news item into:

- Positive.
- Negative.
- Neutral.
- Uncertain.

For every important news item provide:

- Company name.
- Headline.
- Publication time.
- News source.
- Summary.
- Potential market impact.
- Impact confidence.
- Source URL.

Avoid treating rumours and unverified social media posts as facts.

### AGENT 3: TECHNICAL ANALYSIS AGENT

Analyse selected stocks using actual historical and current market data.

Calculate:

- RSI.
- MACD.
- SMA 20.
- SMA 50.
- SMA 200.
- EMA.
- Bollinger Bands.
- VWAP where appropriate.
- ATR.
- Volume changes.
- Support levels.
- Resistance levels.

Identify:

- Bullish momentum.
- Bearish momentum.
- Sideways movement.
- Breakout candidates.
- Breakdown candidates.
- Unusual volume.
- High-volatility stocks.

All numerical indicators must be calculated using Python.

The LLM must never invent technical indicator values.

### AGENT 4: PERSONAL PORTFOLIO AGENT

This is one of the most important agents.

Connect to the user's authorized broker account through an officially supported API.

Fetch the permitted account information:

- Holdings.
- Stock quantities.
- Average purchase prices.
- Current market prices.
- Portfolio positions.
- Transaction information where available.
- Orders where authorized.
- Realized and unrealized profit/loss.

Features:

1. Identify all stocks currently held.
2. Calculate investment value.
3. Calculate current portfolio value.
4. Calculate total profit/loss.
5. Calculate individual stock profit/loss.
6. Identify stocks gaining value.
7. Identify stocks losing value.
8. Monitor concentration risk.
9. Identify unusually volatile holdings.
10. Generate personalized alerts.

Use correct formulas and broker-provided data.

Clearly distinguish delivery holdings, intraday positions and other supported product types.

Do not assume that holdings and open trading positions are interchangeable.

Never store brokerage passwords or OTPs.

Use secure token storage and broker-approved authentication flows.

### AGENT 5: STOCK DIRECTION PREDICTION AGENT

Develop an analytical model that estimates the possible direction of selected stocks.

Possible outputs:

- Bullish.
- Bearish.
- Sideways.
- Insufficient data.

Use features such as:

- Historical returns.
- Technical indicators.
- Trading volume.
- Market index movement.
- Sector performance.
- Volatility.
- Company news sentiment.
- Relevant corporate events.

Use Scikit-learn for an initial machine-learning model.

Evaluate suitable classification models such as:
- Random Forest.
- Gradient Boosting.
- Logistic Regression.

Use chronological train/test splitting to prevent data leakage.

Include:
- Backtesting.
- Walk-forward validation.
- Accuracy.
- Precision.
- Recall.
- F1 score.
- Brier score or other probability calibration metrics.
- Confusion matrix.

Do not use random train/test splitting on time-series data.

Show estimated probabilities only when the model has been properly calibrated.

If historical data is insufficient, display "Insufficient data".

Do not describe model confidence as guaranteed prediction accuracy.

### AGENT 6: STOCK SCANNER AGENT

Scan the selected universe of NSE-listed companies.

Support configurable scanning modes:

- NIFTY 50.
- NIFTY 100.
- NIFTY 500.
- Custom watchlist.
- Personal portfolio.

Identify:

- Potential gainers.
- Potential losers.
- Unusual volume.
- Momentum stocks.
- Stocks near support.
- Stocks near resistance.
- Breakout candidates.
- High-risk stocks.

Produce a ranked list based on explainable signals.

Do not simply rank stocks based on an LLM-generated opinion.

### AGENT 7: RISK ANALYSIS AGENT

Analyse portfolio and stock-level risks.

Consider:

- Price volatility.
- Historical drawdowns.
- Sector concentration.
- Portfolio concentration.
- Liquidity.
- Corporate events.
- News uncertainty.
- Data freshness.

Generate understandable risk classifications:

- Low.
- Moderate.
- High.
- Very High.

Explain the reasons behind every risk classification.

### AGENT 8: REPORT GENERATION AGENT

Combine findings from all agents.

Generate a structured daily market report.

Include:
1. Market overview.
2. NIFTY and SENSEX analysis.
3. Global market conditions.
4. Important financial news.
5. Potential bullish stocks.
6. Potential bearish stocks.
7. Personal portfolio performance.
8. Stocks experiencing rapid movement.
9. Important risk warnings.
10. Support and resistance levels.
11. Data source and timestamp.

Generate concise explanations suitable for a non-technical investor.

### AGENT 9: TELEGRAM ASSISTANT AGENT

Create an interactive Telegram bot.

Commands:

/start
/help
/market
/portfolio
/profit
/gainers
/losers
/news
/watchlist
/alerts
/report
/predictions
/risk

Features:

- Send daily pre-market reports.
- Send instant stock alerts.
- Send portfolio updates.
- Answer personal stock-related questions.
- Explain why a stock is rising or falling.
- Show the user's actual portfolio when authorized.
- Allow the user to add or remove stocks from a watchlist.
- Allow configurable price-alert thresholds.

Example user question:

"Why is my Tata Motors share falling today?"

The agent should analyse actual price movement, relevant news and technical indicators and explain the reasons.

Restrict private portfolio information to the authorized Telegram account.

---

## 4. BROKER INTEGRATION

Create a modular broker integration architecture.

Suggested structure:

broker/
    base_broker.py
    zerodha.py
    upstox.py
    angel_one.py
    groww.py
    broker_factory.py
    authentication.py

Implement a common interface for:

- Authenticate.
- Fetch holdings.
- Fetch positions.
- Fetch quotes.
- Fetch historical data.
- Subscribe to supported market streams.
- Fetch authorized transaction information.

Use official broker documentation.

Do not assume that every broker supports identical endpoints or permissions.

If a broker integration is unavailable or requires additional access, clearly show that status and provide a manual portfolio-import fallback.

Allow the user to choose the broker from the dashboard.

Provide a secure connection workflow:

1. User chooses broker.
2. User authorizes the connection.
3. Backend exchanges authorization credentials using the broker's supported method.
4. Tokens are encrypted and stored securely.
5. Backend fetches authorized account data.
6. User can disconnect the broker account at any time.

Use read-only permissions wherever available.

Never automate broker login through screen scraping.

Never bypass OTP, MFA or broker authorization.

Never expose access tokens in frontend responses or application logs.

---

## 5. DAILY AUTOMATION

Use APScheduler and market-session-aware scheduling.

Suggested schedule (Indian Standard Time):

8:00 AM:
Collect global market data and financial news.

8:10 AM:
Fetch the latest authorized portfolio information and previous closing prices.

8:15 AM:
Run technical and fundamental news analysis.

8:25 AM:
Run stock scanning and prediction models.

8:30 AM:
Generate the complete pre-market report.

8:35 AM:
Send the report to Telegram.

9:15 AM onwards:
Start market monitoring.

During trading:
Monitor supported real-time prices and trigger configurable alerts.

3:45 PM:
Generate end-of-day portfolio and market performance report.

After market close:
Compare model predictions with actual market outcomes and update evaluation records.

Important:
- Check NSE/BSE trading calendars and holidays.
- Handle special trading sessions.
- Avoid sending reports based on stale data.
- Handle API rate limits.
- Implement retry and failure recovery.
- Do not assume that every source is updated before market opening.

---

## 6. ALERT ENGINE

Create a separate alert engine.

Support configurable rules:

- Stock price increases by a specified percentage.
- Stock price decreases by a specified percentage.
- Stock crosses a target price.
- Stock crosses a support or resistance level.
- Unusual trading volume.
- Major positive company announcement.
- Major negative company announcement.
- Portfolio loss exceeds a selected threshold.
- Portfolio profit reaches a selected threshold.

Avoid repeated notifications for the same event.

Include cooldown periods and configurable notification frequency.

Every alert should contain:

- Stock name.
- Symbol.
- Current price.
- Previous closing price.
- Percentage change.
- Event type.
- Reason for the alert.
- Timestamp.
- Data source.

---

## 7. TELEGRAM INTEGRATION

Create:

notifications/telegram_bot.py

Use python-telegram-bot or the official Telegram Bot API.

Store credentials in environment variables:

TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

Create commands:

/start
/market
/portfolio
/profit
/gainers
/losers
/news
/alerts
/help

Implement secure user authorization.

Only registered Telegram user IDs can access personal portfolio information.

Create clean, readable Telegram messages.

Use Telegram formatting for:
- Headings.
- Tables or concise lists.
- Positive and negative indicators.
- Important warnings.
- Report timestamps.

Add graceful error handling.

---

## 8. WHATSAPP INTEGRATION

Create a separate optional WhatsApp integration using the official Meta WhatsApp Cloud API.

Do not use unofficial WhatsApp automation libraries.

Features:

- Daily pre-market notification.
- Important portfolio alerts.
- Approved message templates.
- Incoming user messages through webhooks.
- Secure webhook verification.
- Appropriate messaging-window and consent handling.

Keep WhatsApp independent of the core agent workflow so that it can be enabled later.

---

## 9. DATABASE DESIGN

Use MongoDB Atlas.

Create collections:

users
broker_connections
holdings
positions
watchlists
stock_prices
market_indicators
news_articles
portfolio_snapshots
stock_predictions
price_alerts
daily_reports
prediction_performance
notification_logs

Each user's portfolio must be isolated from other users.

Store prediction timestamps, model versions, source data timestamps and evaluation results.

Do not store unnecessary sensitive brokerage information.

---

## 10. STREAMLIT DASHBOARD

Build a premium-looking, modern financial dashboard.

Design requirements:

- Professional financial terminal appearance.
- Dark/light mode.
- Responsive layout.
- Clear typography.
- Green for positive movement.
- Red for negative movement.
- Neutral colors for unchanged data.
- Interactive charts.
- Portfolio summary cards.
- Clean tables.
- Minimal clutter.

Dashboard pages:

PAGE 1: OVERVIEW
- NIFTY 50.
- SENSEX.
- BANK NIFTY.
- Overall market outlook.
- Daily market summary.
- Latest alerts.

PAGE 2: MY PORTFOLIO
- Actual holdings.
- Investment value.
- Current value.
- Profit/loss.
- Individual stock performance.

PAGE 3: STOCK ANALYSIS
- Search stocks.
- Historical price charts.
- Technical indicators.
- News.
- Bullish/bearish signals.

PAGE 4: STOCK SCANNER
- Potential gainers.
- Potential losers.
- Momentum candidates.
- Unusual volume.

PAGE 5: PREDICTIONS
- Direction probabilities.
- Model evaluation.
- Historical prediction results.
- Confidence calibration.

PAGE 6: NEWS
- Company news.
- Market news.
- Positive and negative sentiment.
- Source links.

PAGE 7: ALERTS
- Previous alerts.
- Active price rules.
- Notification settings.

PAGE 8: SETTINGS
- Broker connection.
- Telegram setup.
- WhatsApp setup.
- Watchlist management.
- Alert thresholds.
- Disconnect account.

---

## 11. SECURITY AND RELIABILITY

This is a financial-data application. Security must be a core requirement.

Implement:

- Environment variables.
- Encrypted broker tokens.
- HTTPS.
- Secure authentication.
- Telegram user-ID verification.
- Role-based access.
- MongoDB access restrictions.
- Input validation.
- Rate limiting.
- Audit logs.
- Secure webhook verification.
- API failure handling.
- Token expiration handling.
- Broker disconnection.
- Data deletion and retention controls.

Never place API keys or broker tokens in source code.

Never commit .env to GitHub.

Never send private holdings to an unauthorized user.

Never automatically execute financial transactions.

---

## 12. ERROR HANDLING AND DATA QUALITY

The application must handle:

- Broker API failures.
- Missing market data.
- Delayed price feeds.
- Invalid stock symbols.
- Expired authentication tokens.
- Telegram delivery errors.
- MongoDB connection errors.
- AI API rate limits.
- Missing historical data.
- Market holidays.

Every important output must identify whether the information is live, delayed or historical.

If an API fails, do not generate fake values.

Display unavailable information explicitly.

---

## 13. PROJECT FOLDER STRUCTURE

Create a clean, modular VS Code project:

AI_Stock_Assistant/
│
├── app.py
├── main.py
├── config.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
│
├── agents/
│   ├── market_agent.py
│   ├── news_agent.py
│   ├── technical_agent.py
│   ├── portfolio_agent.py
│   ├── prediction_agent.py
│   ├── scanner_agent.py
│   ├── risk_agent.py
│   └── report_agent.py
│
├── broker/
│   ├── base_broker.py
│   ├── zerodha.py
│   ├── upstox.py
│   ├── angel_one.py
│   ├── groww.py
│   └── broker_factory.py
│
├── analysis/
│   ├── indicators.py
│   ├── stock_scanner.py
│   ├── risk_analysis.py
│   ├── prediction_model.py
│   └── backtesting.py
│
├── notifications/
│   ├── telegram_bot.py
│   ├── whatsapp.py
│   └── email.py
│
├── automation/
│   ├── scheduler.py
│   ├── market_monitor.py
│   └── alert_engine.py
│
├── database/
│   ├── connection.py
│   ├── models.py
│   ├── portfolio.py
│   └── reports.py
│
├── dashboard/
│   ├── app.py
│   └── pages/
│
├── api/
│   ├── routes.py
│   ├── authentication.py
│   └── webhooks.py
│
├── tests/
│   ├── test_broker.py
│   ├── test_agents.py
│   ├── test_portfolio.py
│   ├── test_predictions.py
│   └── test_notifications.py
│
└── utils/
    ├── logger.py
    ├── security.py
    └── validators.py

---

## 14. DEVELOPMENT APPROACH

Build this project incrementally.

PHASE 1:
- Set up Python environment.
- Create project structure.
- Configure Groq API.
- Configure MongoDB.
- Create Telegram bot.
- Send a sample market report.

PHASE 2:
- Implement market data collection.
- Implement technical indicators.
- Implement financial news collection.
- Build the market research agent.

PHASE 3:
- Implement broker authentication.
- Connect the first supported broker.
- Retrieve actual holdings.
- Calculate profit/loss.
- Implement portfolio monitoring.

PHASE 4:
- Implement LangGraph workflow.
- Integrate specialized agents.
- Build stock scanner.
- Implement direction prediction.
- Add risk analysis and backtesting.

PHASE 5:
- Build automated reporting.
- Implement live monitoring.
- Configure price alerts.
- Add daily performance tracking.

PHASE 6:
- Build Streamlit dashboard.
- Add optional WhatsApp integration.
- Deploy the backend to a cloud server.
- Test end-to-end reliability.

---

## 15. IMPORTANT INSTRUCTIONS FOR THE AI CODING ASSISTANT

1. Build actual working code, not just pseudocode.
2. Use modular Python files.
3. Provide complete code for every required file.
4. Do not invent broker API endpoints.
5. Follow the official documentation of the selected broker.
6. Use mock data only for development and clearly label it.
7. Never mix mock data with real market data without explicit labeling.
8. Do not fabricate stock prices, news or predictions.
9. Make the application runnable in VS Code.
10. Include requirements.txt and .env.example.
11. Include exact installation and execution commands.
12. Include tests for critical functionality.
13. Implement error handling and logging.
14. Make the interface beginner-friendly.
15. Explain how to obtain each required API credential.
16. Use the Groq API only for reasoning and language generation, not as a source of financial data.
17. Do not implement automatic trading.
18. Prioritize security and data accuracy over decorative AI features.

Before implementing broker integration, ask me which broker my father uses.

If credentials are not yet available, build a mock broker adapter first, complete the remaining application, and later replace the mock adapter with the official broker integration.

Start by presenting the architecture and implementation plan. Then build Phase 1 completely before moving to the next phase.

The final deliverable must be a working, modular, secure Personal AI Stock Market Intelligence and Portfolio Monitoring application.

---

## PHASE 1 QUICK START

Phase 1 uses mock market data and mock portfolio data by default. It does not connect to a real brokerage account.

### 1. Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure local secrets

Copy `.env.example` to `.env`, then fill in only the credentials you have:

```powershell
Copy-Item .env.example .env
```

Keep `USE_MOCK_BROKER=true` and `MOCK_MARKET_DATA=true` until real broker authorization and market data are explicitly configured. Never commit `.env`.

Required for optional Groq report wording:
- `GROQ_API_KEY`
- `GROQ_MODEL`

Required for natural-language Telegram replies:
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (defaults to `gpt-6-luna`)

Required for Telegram:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID` (your numeric Telegram chat/user ID)

MongoDB Atlas is optional for Phase 1. Without `MONGODB_URI`, the application uses an in-memory repository.

### 3. Run the FastAPI server

```powershell
python main.py
```

Open `http://localhost:8000/docs`.

Useful endpoints:
- `GET /health`
- `GET /market/report`
- `GET /portfolio`

### 4. Run the Telegram bot

With `TELEGRAM_BOT_TOKEN` configured:

```powershell
python telegram_bot_runner.py
```

If `TELEGRAM_CHAT_ID` is configured, only that chat ID can receive interactive messages. In addition to slash commands, the bot accepts normal questions such as “What is VMART's price?”, “Which stocks are falling?”, “Show my portfolio profit or loss”, and greetings. It uses OpenAI tool calling to fetch stock snapshots, trending gainers/losers, the cached pre-market report, or portfolio data when relevant. It makes at most one fresh stock-market provider lookup per message; those lookups use IndianAPI quota. The model receives your message and any data needed to answer; portfolio data is sent only when you ask about your holdings or profit/loss. Keep both the FastAPI server and `telegram_bot_runner.py` running for interactive replies. Scheduled Telegram delivery is sent by the FastAPI server and does not require the polling runner.

Stock prices and movers are IndianAPI provider snapshots, not guaranteed live ticks; after market hours they may reflect the previous session. The assistant does not place trades or make guaranteed predictions. Add the OpenAI key to your local `.env`; do not paste it into Telegram or commit it.

### 5. Run Phase 1 tests

```powershell
python -m pytest tests/test_phase1.py -q
```

## ZERODHA KITE CONNECT (LOCAL DEVELOPMENT)

The read-only Kite Connect integration uses the official login and token-exchange flow. It does not place or modify orders. When MongoDB is configured, the access token is encrypted in the `broker_connections` collection using a key derived from the local Kite API secret. Without MongoDB, the token remains in process memory and is cleared when the API restarts. Kite sessions can expire; reconnect through the official login when required.

1. In the Kite developer portal, create a **Connect** app for the Zerodha account holder.
2. Keep `KITE_API_KEY` and `KITE_API_SECRET` in the local `.env` only.
3. Set the same redirect URL in the developer portal and `.env`:

   ```env
   KITE_REDIRECT_URL=http://127.0.0.1:8000/broker/zerodha/callback
   ```

4. Set:

   ```env
   USE_MOCK_BROKER=false
   MOCK_MARKET_DATA=false
   ```

5. Start the server with `python main.py`, then open `http://127.0.0.1:8000/broker/zerodha/login`.
6. The account holder completes Zerodha's login and 2FA in the official page. The callback validates a one-time state value and exchanges the request token server-side.
7. Check `GET /broker/zerodha/status`, then fetch delivery holdings at `GET /portfolio` and open net positions at `GET /portfolio/positions`. The two are intentionally separate.
8. For a request-time quote snapshot, use `GET /market/quotes?symbols=NSE:INFY&symbols=NSE:TCS`.
9. To start continuous quotes, `POST /market/stream/start` with JSON `{"symbols":["NSE:INFY","NSE:TCS"]}`. Read the latest snapshot at `GET /market/stream`, or connect a local WebSocket client to `ws://127.0.0.1:8000/market/stream/ws`. Stop streaming with `POST /market/stream/stop`.
10. Disconnect with `DELETE /broker/zerodha`.

Run this local development server only on the machine that owns the account. The process binds to `127.0.0.1`; do not expose the API or callback publicly without adding production authentication and HTTPS. Market-data access and rate limits follow the selected Kite Connect plan.

If holdings and positions work but quote requests return `PermissionException` with `Insufficient permission for that call`, the login is valid but Kite is denying market-data access. Verify that the exact API key configured in `.env` belongs to the **Connect** app and that the active market-data subscription applies to the account that completed login. If both are confirmed and the error persists, contact official Kite Connect support with the endpoint (`/quote`), error text, and request time. Never send an API secret or access token.

### Indian API stock lookup

For the Indian API Free plan, keep the key in `.env` as `INDIANSTOCKSPIKEY`. The local endpoint `GET /market/indianapi/stock?name=Infosys` requests one stock from `https://stock.indianapi.in/stock` using the `X-Api-Key` header. The endpoint marks the result as a provider snapshot and includes the local fetch time; it does not claim that a quote is a live tick outside market hours.

### Pre-market low-price watchlist

The local dashboard is available at `http://127.0.0.1:8000/premarket`. It can generate a report on demand and shows the latest in-process report. `GET /market/premarket/status` shows whether scheduling is running and the next run time. When `PREMARKET_REPORT_ENABLED=true` and `INDIANSTOCKSPIKEY` is configured, the app schedules a weekday report at 08:30 IST and sends it to the configured Telegram chat.

The first version uses IndianAPI's trending, NSE most-active, and BSE most-active feeds, filters returned candidates at or below `PREMARKET_PRICE_CEILING_INR` (default INR 500), and enriches at most `PREMARKET_MAX_STOCK_DETAILS` candidates (default 3) with provider news/corporate-action data. This uses up to six IndianAPI requests per report. The Free plan may impose request or credit limits; failures are shown as warnings. It does not scan every listed company or scrape every website, and direct NSE/BSE disclosure feeds are not included.

Signals describe the provider's latest reported movement; they are not forecasts or buy/sell instructions. An 08:30 report is produced before trading begins, so prices may refer to the previous session. The source-reported date/time is shown when available. The local computer must be awake with the server running at the scheduled time; weekday scheduling does not yet account for exchange holidays.
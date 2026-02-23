# 📈 SMC Stock Sniper Bot

A Python-based algorithmic trading bot that combines **Smart Money Concepts (SMC)** strategy with **AI-powered sentiment analysis** to trade individual stocks. Built on top of the Alpaca API with FinBERT financial sentiment analysis and Finnhub news data.

---

## ✨ Key Features

- **SMC Strategy Logic:** Automatically scans 5-minute and daily candles for liquidity sweeps, Fair Value Gaps (FVG), and order blocks
- **AI Sentiment Filter:** Uses FinBERT — a financial-domain BERT model — to analyze real-time news headlines before every trade. Bearish news vetoes bullish signals and vice versa
- **Earnings Safety Check:** Automatically detects upcoming earnings dates via Finnhub and blocks new trades 2 days before to avoid earnings volatility
- **Dynamic Risk Management:** Sizes positions to risk exactly 1% of current account balance per trade, targeting a 1:1.5 Risk/Reward ratio
- **Trailing Kill Switch:** Locks in profits by shutting down the bot if the account drops 30% from its all-time high
- **Market Hours Aware:** Unlike crypto bots, automatically sleeps when the stock market is closed (4:00 PM EST) and wakes up at open (9:30 AM EST)
- **Paper Trading Mode:** Simulates order execution safely before going live — toggle with a single variable
- **Telegram Integration:** Sends real-time trade alerts (Open, Close, Stop-Loss moves) and hourly heartbeat status updates directly to your phone
- **Sentiment Caching:** Caches FinBERT sentiment results for 1 hour to avoid redundant API calls and speed up scan cycles
- **Standardized Logging:** Records all trades, durations, and PnL into a clean `trade_journal.csv` for easy analysis

---

## 📂 File Structure

```
Stock-Trading-Bot/
├── .env                  ← API keys and Telegram credentials (never commit this!)
├── .gitignore            ← Ensures .env and other sensitive files are excluded
├── client.py             ← Alpaca API client: fetches candles, checks market hours
├── strategy.py           ← SMC brain: detects order blocks, FVGs, trend, fakeouts
├── sentiment.py          ← AI layer: FinBERT sentiment + Finnhub news + earnings check
├── risk.py               ← Position sizing, balance tracking, PnL math
├── live_main.py          ← Main execution loop: ties everything together
├── journal.py            ← Logs all trades to trade_journal.csv
├── notifications.py      ← Telegram alert helpers
├── performance_summary.py← Analyzes trade journal for performance stats
├── test_risk.py          ← Unit tests for risk management math
├── ob_fvg.py             ← Order block and Fair Value Gap detection
├── trendline.py          ← Trend detection logic
├── fakeout.py            ← Fakeout/liquidity sweep detection
└── structure.py          ← Market structure and swing point detection
```

---

## 🤖 How the AI Sentiment Works

Before every trade signal is acted on, the bot runs a 3-step AI pipeline:

**Step 1 — News Fetch**
The bot pulls the 10 most recent news headlines for the target stock using the Finnhub API.

**Step 2 — FinBERT Analysis**
Headlines are passed through [FinBERT](https://huggingface.co/ProsusAI/finbert) — a BERT model specifically fine-tuned on financial text. Unlike general sentiment models, FinBERT understands financial language and scores each headline as `positive`, `negative`, or `neutral`.

**Step 3 — Sentiment Veto**
The aggregated sentiment score acts as a filter on top of the SMC signal:
- If SMC says **BUY** but sentiment is **bearish** → trade is skipped
- If SMC says **SELL** but sentiment is **bullish** → trade is skipped
- If sentiment is **neutral** → SMC signal passes through unchanged

This prevents the bot from entering technically valid setups that are contradicted by real-world news — a common failure mode of pure price-action bots on stocks.

Results are cached for 1 hour so FinBERT doesn't re-analyze identical headlines every 5 minutes.

---

## ⚙️ Setup & Installation

### 1. Prerequisites

- Python 3.10+
- An [Alpaca](https://alpaca.markets) account (free, paper trading available)
- A [Finnhub](https://finnhub.io) account (free tier is sufficient)
- A Telegram bot token and chat ID for notifications

### 2. Virtual Environment

```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
```

### 3. Install Dependencies

```bash
python -m pip install alpaca-py python-dotenv requests pandas transformers torch finnhub-python pytz
```

> ⚠️ Note: `torch` is approximately 1-2GB. Allow extra time for the first install.

### 4. Environment Variables

Create a `.env` file in the project root:

```
ALPACA_API_KEY=your_alpaca_key_here
ALPACA_SECRET_KEY=your_alpaca_secret_here
FINNHUB_API_KEY=your_finnhub_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
```

> ⚠️ Never commit your `.env` file. It is already excluded via `.gitignore`.

### 5. Configure Your Target Stock

Open `live_main.py` and set your desired stock symbol:

```python
SYMBOL = "NVDA"   # Change to any stock: TSLA, AAPL, MSFT, etc.
BALANCE = 20000.0 # Your starting paper balance
PAPER_MODE = True # Set to False only when ready for live trading
```

### 6. Run the Bot

```bash
python live_main.py
```

The bot will automatically:
- Sleep when the market is closed
- Skip trades if earnings are within 2 days
- Send a startup message and hourly heartbeats to your Telegram

### 7. Run Unit Tests

```bash
python test_risk.py
```

---

## 🔄 Switching Between Paper and Live Trading

In `live_main.py`, toggle this single variable:

```python
PAPER_MODE = True   # Paper trading (safe, simulated)
PAPER_MODE = False  # Live trading (real money)
```

When `PAPER_MODE = True`, the bot uses Alpaca's paper trading endpoint automatically. No other changes needed.

---

## 📊 Viewing Performance

After the bot has made trades, run:

```bash
python performance_summary.py
```

This reads your `trade_journal.csv` and prints a summary of win rate, average PnL, best/worst trades, and overall performance.

---

## ⚠️ Disclaimer

**This software is for educational and research purposes only.** Algorithmic trading involves significant risk of loss. The kill switch and risk management features are mitigations, not guarantees. Always run in Paper Mode extensively before risking real capital. Past performance does not guarantee future results.
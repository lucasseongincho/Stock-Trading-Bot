import finnhub
import os
import time
from datetime import datetime, timedelta
from transformers import pipeline
from dotenv import load_dotenv

load_dotenv()

# Initialize Finnhub client
finnhub_client = finnhub.Client(api_key=os.getenv("FINNHUB_API_KEY"))

# Load FinBERT
print("Loading FinBERT model...")
finbert = pipeline(
    "text-classification",
    model="ProsusAI/finbert",
    tokenizer="ProsusAI/finbert"
)
print("FinBERT ready!")

# Cache storage
_sentiment_cache = {}
_cache_time = {}


def get_sentiment(symbol):
    """
    Fetches latest news for a stock and returns overall sentiment.
    Caches result for 1 hour to avoid redundant API calls.
    Returns: "bullish", "bearish", or "neutral"
    """
    # Return cached result if less than 1 hour old
    if symbol in _sentiment_cache:
        if time.time() - _cache_time[symbol] < 3600:
            print(f"[Sentiment] Using cached result for {symbol}: {_sentiment_cache[symbol].upper()}")
            return _sentiment_cache[symbol]

    try:
        today = datetime.now().strftime("%Y-%m-%d")
        week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

        news = finnhub_client.company_news(symbol, _from=week_ago, to=today)

        if not news:
            print(f"[Sentiment] No news found for {symbol} — defaulting to neutral")
            return "neutral"

        headlines = [article['headline'] for article in news[:10] if article.get('headline')]

        if not headlines:
            print(f"[Sentiment] No headlines found for {symbol} — defaulting to neutral")
            return "neutral"

        print(f"[Sentiment] Analyzing {len(headlines)} headlines for {symbol}...")
        for h in headlines:
            print(f"  → {h}")

        # Run FinBERT
        results = finbert(headlines, truncation=True, max_length=512)

        # Tally scores
        scores = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
        for r in results:
            scores[r['label']] += r['score']

        print(f"[Sentiment] Scores → {scores}")

        top = max(scores, key=scores.get)
        if top == "positive":
            result = "bullish"
        elif top == "negative":
            result = "bearish"
        else:
            result = "neutral"

        # Cache the result
        _sentiment_cache[symbol] = result
        _cache_time[symbol] = time.time()

        return result

    except Exception as e:
        print(f"[Sentiment] Error: {e} — defaulting to neutral")
        return "neutral"


def is_earnings_soon(symbol, days_ahead=2):
    """
    Returns True if the stock has earnings within the next X days.
    If True, the bot will skip trading to avoid earnings volatility.
    """
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        future = (datetime.now() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

        calendar = finnhub_client.earnings_calendar(
            _from=today,
            to=future,
            symbol=symbol
        )

        earnings_list = calendar.get('earningsCalendar', [])

        if earnings_list:
            date = earnings_list[0].get('date', 'unknown')
            print(f"[Earnings] ⚠️ {symbol} has earnings on {date} — skipping trades")
            return True

        return False

    except Exception as e:
        print(f"[Earnings] Error checking calendar: {e}")
        return False


if __name__ == "__main__":
    for symbol in ["TSLA", "NVDA", "AAPL"]:
        result = get_sentiment(symbol)
        print(f"Final sentiment for {symbol}: {result.upper()}\n")
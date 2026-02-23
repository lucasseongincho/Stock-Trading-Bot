from alpaca.trading.client import TradingClient
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("ALPACA_API_KEY")
SECRET_KEY = os.getenv("ALPACA_SECRET_KEY")

# Trading client - for placing orders, checking account
trading_client = TradingClient(API_KEY, SECRET_KEY, paper=True)

# Data client - for fetching price candles
data_client = StockHistoricalDataClient(API_KEY, SECRET_KEY)


def get_account():
    return trading_client.get_account()


def get_bars(symbol, timeframe=TimeFrame.Minute, limit=100):
    """
    Fetch OHLCV candles for a given stock symbol.
    Similar to how you pulled candles from Coinbase.
    """
    request = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=timeframe,
        start=datetime.now() - timedelta(days=5),
        limit=limit
    )
    bars = data_client.get_stock_bars(request)
    df = bars.df.reset_index(level=0, drop=True)  # removes symbol from index
    df.index = df.index.tz_convert("America/New_York")
    return df


def is_market_open():
    """
    Stocks only trade 9:30 AM - 4:00 PM EST on weekdays.
    This is the biggest difference from crypto which trades 24/7.
    """
    clock = trading_client.get_clock()
    return clock.is_open


def get_current_price(symbol):
    bars = get_bars(symbol, timeframe=TimeFrame.Minute, limit=1)
    return bars["close"].iloc[-1]

if __name__ == "__main__":
    print("Market Open:", is_market_open())
    print("Current SPY Price:", get_current_price("SPY"))
    df = get_bars("SPY", limit=10)
    print(df.tail())
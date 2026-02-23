import os
import sys
import time
import requests
import pandas as pd
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.data.timeframe import TimeFrame

from client import trading_client, get_bars, is_market_open
from strategy import SMCStrategy
from risk import RiskManager
from sentiment import get_sentiment, is_earnings_soon
import journal


# --- 1. SETUP & ENV ---
base_dir = Path(__file__).resolve().parent
load_dotenv(dotenv_path=base_dir / ".env")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

# --- 2. CONFIGURATION ---
PAPER_MODE = True
SYMBOL = "TSLA"       # Stock to trade — change this to any stock you want
BALANCE = 20000.0
TOTAL_TRADES = 0
IS_IN_POSITION = False

# 📈 KILL SWITCH
HIGH_WATER_MARK = BALANCE
MAX_DRAWDOWN_PERCENT = 0.30

HEARTBEAT_INTERVAL = 3600
last_heartbeat_time = 0

# 🧠 INITIALIZE STRATEGY & RISK
strategy = SMCStrategy()
risk = RiskManager(initial_balance=BALANCE)

# --- 3. HELPER FUNCTIONS ---

def send_telegram(message):
    prefix = "🚨 [LIVE SNIPER] " if not PAPER_MODE else "📝 [PAPER SNIPER] "
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, json={"chat_id": CHAT_ID, "text": prefix + message}, timeout=10)
    except Exception as e:
        print(f"Telegram Error: {e}")


def get_current_price(symbol):
    bars = get_bars(symbol, timeframe=TimeFrame.Minute, limit=1)
    return float(bars["close"].iloc[-1])


def place_order(symbol, qty, side):
    """
    Places a paper or live order via Alpaca.
    In PAPER_MODE, this hits the paper trading endpoint automatically
    since trading_client was initialized with paper=True.
    """
    if PAPER_MODE:
        print(f"[PAPER] Would place {side} order: {qty} shares of {symbol}")
        return True

    try:
        order = trading_client.submit_order(
            MarketOrderRequest(
                symbol=symbol,
                qty=qty,
                side=OrderSide.BUY if side == "BUY" else OrderSide.SELL,
                time_in_force=TimeInForce.DAY
            )
        )
        print(f"Order placed: {order.id}")
        return True
    except Exception as e:
        print(f"Order Error: {e}")
        return False


def manage_trade(entry, sl, tp_final, qty, side, entry_unix):
    global IS_IN_POSITION, BALANCE, TOTAL_TRADES
    IS_IN_POSITION = True

    risk_dist = abs(entry - sl)
    tp_safety = entry + risk_dist if side == 'BUY' else entry - risk_dist

    is_breakeven = False
    final_exit_price = entry

    msg = f"🟢 Trade Opened: {side} {qty} shares of {SYMBOL}\nEntry: {entry}\nSL: {sl}\nTarget (1.5R): {tp_final}"
    send_telegram(msg)
    print("\n" + msg)

    while True:
        try:
            # ⚠️ STOCK MARKET HOURS CHECK
            # If market closes while we're in a trade, exit cleanly
            if not is_market_open():
                print("⚠️ Market closed while in trade — exiting position")
                final_exit_price = get_current_price(SYMBOL)
                break

            price = get_current_price(SYMBOL)

            # 1. Stop Loss
            if (side == 'BUY' and price <= sl) or (side == 'SELL' and price >= sl):
                final_exit_price = sl
                break

            # 2. Take Profit
            if (side == 'BUY' and price >= tp_final) or (side == 'SELL' and price <= tp_final):
                final_exit_price = tp_final
                break

            # 3. Breakeven
            if not is_breakeven:
                if (side == 'BUY' and price >= tp_safety) or (side == 'SELL' and price <= tp_safety):
                    sl = entry
                    is_breakeven = True
                    alert = f"🛡️ Safety reached! Stop Loss moved to Breakeven ({entry})"
                    send_telegram(alert)
                    print(alert)

            time.sleep(5)

        except Exception as e:
            print(f"Monitor Error: {e}")
            time.sleep(5)

    # Calculate PnL
    direction_mult = 1 if side == 'BUY' else -1
    pnl = (final_exit_price - entry) * qty * direction_mult

    BALANCE += pnl
    risk.current_balance = BALANCE
    TOTAL_TRADES += 1

    # Log to journal
    try:
        journal.log_trade({
            'entry_unix': entry_unix,
            'exit_unix': time.time(),
            'pair': SYMBOL,
            'side': side,
            'entry_price': entry,
            'exit_price': final_exit_price,
            'tp1_price': tp_safety,
            'tp2_price': tp_final,
            'sl_price': sl,
            'pnl': round(pnl, 2),
            'balance': round(BALANCE, 2)
        })
    except Exception as e:
        print(f"Journal Error: {e}")

    close_msg = f"🏁 Trade Closed at {final_exit_price}\nPnL: ${round(pnl, 2)}\nNew Balance: ${round(BALANCE, 2)}"
    send_telegram(close_msg)
    print("\n" + close_msg)
    IS_IN_POSITION = False


# --- 4. MAIN LOOP ---

def run_bot():
    global last_heartbeat_time, HIGH_WATER_MARK

    print(f"--- STOCK SNIPER BOT ONLINE ---")
    send_telegram(f"🚀 Stock Sniper Bot is ONLINE.\nMode: {'PAPER' if PAPER_MODE else 'LIVE'}\nSymbol: {SYMBOL}\nStarting Balance: ${BALANCE}")

    while True:
        try:
            # 📈 UPDATE HIGH WATER MARK
            if BALANCE > HIGH_WATER_MARK:
                HIGH_WATER_MARK = BALANCE

            dynamic_kill_limit = HIGH_WATER_MARK * (1.0 - MAX_DRAWDOWN_PERCENT)

            # 🛑 KILL SWITCH
            if BALANCE <= dynamic_kill_limit:
                msg = (f"🚨 FATAL: Balance dropped to ${round(BALANCE, 2)}.\n"
                       f"📉 30% drop from peak (${round(HIGH_WATER_MARK, 2)}).\n"
                       f"🛑 Kill Switch Activated. Bot shutting down.")
                print("\n" + msg)
                send_telegram(msg)
                sys.exit()

            # 💓 HEARTBEAT
            current_time = time.time()
            if current_time - last_heartbeat_time >= HEARTBEAT_INTERVAL:
                status_msg = (
                    f"💓 Heartbeat Status\n"
                    f"💰 Balance: ${round(BALANCE, 2)}\n"
                    f"🏔️ Peak Balance: ${round(HIGH_WATER_MARK, 2)}\n"
                    f"🛑 Kill Limit: ${round(dynamic_kill_limit, 2)}\n"
                    f"📊 Total Trades: {TOTAL_TRADES}\n"
                    f"🔎 Scanning: {SYMBOL}"
                )
                send_telegram(status_msg)
                last_heartbeat_time = current_time

            # ⏰ MARKET HOURS CHECK
            # Stocks only trade 9:30 AM - 4:00 PM EST — unlike crypto
            if not is_market_open():
                print("💤 Market is closed. Waiting 60 seconds...")
                time.sleep(60)
                continue

            if IS_IN_POSITION:
                time.sleep(60)
                continue

            # Sync to next 5-minute candle
            wait = 300 - (int(time.time()) % 300) + 2
            print(f"⌛ Syncing... scanning in {wait}s")
            time.sleep(wait)

            # 📡 FETCH DATA
            # 5-minute candles for SMC signals (same as your crypto bot)
            df_5m = get_bars(SYMBOL, timeframe=TimeFrame.Minute, limit=150)

            # Daily candles for HTF bias (replaces your 6hr Coinbase candles)
            df_daily = get_bars(SYMBOL, timeframe=TimeFrame.Day, limit=50)

            if df_5m.empty:
                print("⚠️ Empty data received. Retrying...")
                continue

            # 📅 EARNINGS SAFETY CHECK
            if is_earnings_soon(SYMBOL):
                print(f"⚠️ Earnings coming up for {SYMBOL} — no new trades today")
                time.sleep(300)
                continue

            # 🤖 GET AI SENTIMENT
            sentiment = get_sentiment(SYMBOL)
            print(f"[Sentiment] {SYMBOL}: {sentiment.upper()}")

            # 🧠 RUN SMC STRATEGY
            signal_data = strategy.check_setup(df_5m, df_daily, sentiment_score=sentiment)

            if signal_data:
                side = signal_data['type']
                entry = signal_data['entry_price']
                sl = signal_data['stop_loss']

                # 🛡️ MINIMUM STOP LOSS FILTER
                # Reject trades where SL is less than 0.3% away — too tight for stocks
                sl_distance_pct = abs(entry - sl) / entry
                if sl_distance_pct < 0.005:
                    print(f"⚠️ Stop loss too tight ({sl_distance_pct:.4%}) — skipping trade")
                    continue

                # 🧮 POSITION SIZING
                qty = risk.calculate_size(entry, sl)

                if qty > 0:
                    risk_dist = abs(entry - sl)
                    tp_final = entry + (risk_dist * risk.rr_ratio) if side == 'BUY' else entry - (risk_dist * risk.rr_ratio)

                    # Place order
                    placed = place_order(SYMBOL, qty, side)

                    if placed:
                        manage_trade(entry, sl, round(tp_final, 2), qty, side, time.time())
            else:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] No setup found for {SYMBOL}")

        except Exception as e:
            print(f"Main Loop Error: {e}")
            time.sleep(30)


if __name__ == "__main__":
    run_bot()
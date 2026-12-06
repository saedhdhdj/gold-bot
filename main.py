import requests, time, yfinance as yf
import pandas as pd
from datetime import datetime, timezone, timedelta

# حط التوكن الجديد هون بعد ما تعمل revoke من BotFather
TOKEN = "9160883520:AAEtngxIVhNETE0C2xPANlbDFxYS2cbQBn0"
CHAT_ID = "9256773649"

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print("send error", e)

def get_data():
    try:
        df = yf.download("GC=F", period="1d", interval="5m", progress=False, auto_adjust=False)
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception as e:
        print("data error", e)
        return None

def get_rsi(df, period=14):
    try:
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = -delta.where(delta < 0, 0).rolling(period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return float(rsi.iloc[-1])
    except:
        return 50

def get_news():
    try:
        url = "https://cdn-nfs.faireconomy.media/ff_calendar_thisweek.json"
        r = requests.get(url, timeout=10)
        data = r.json()
        out = []
        for n in data:
            if n.get("country") in ("USD", "ALL") and n.get("impact") in ("High", "Medium"):
                dt = datetime.strptime(n["date"] + " " + n["time"], "%Y-%m-%d %I:%M%p").replace(tzinfo=timezone.utc)
                out.append((dt, n.get("title", "")))
        return out
    except Exception as e:
        print("news error", e)
        return []

# رد على /start
last_update_id = 0
def check_messages():
    global last_update_id
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/getUpdates?offset={last_update_id+1}&timeout=2"
        r = requests.get(url, timeout=5).json()
        for u in r.get("result", []):
            last_update_id = u["update_id"]
            txt = u.get("message", {}).get("text", "")
            if txt:
                send("انا شغال ✅\nبفحص الذهب كل 3 دقايق\nبيع: RSI > 70 عند المقاومة\nشراء: RSI < 30 عند الدعم")
    except Exception as e:
        print("poll error", e)

def main():
    send("تم تشغيل البوت ✅\nفحص كل 3 دقايق | RSI 70 / 30")
    last_heartbeat = time.time()
    last_signal = None
    last_sent_news = set()

    while True:
        check_messages()
        df = get_data()

        # اخبار
        try:
            now = datetime.now(timezone.utc)
            for dt, title in get_news():
                diff = (dt - now).total_seconds() / 60
                if 0 <= diff <= 20 and title not in last_sent_news:
                    send(f"⚠️ خبر مهم بعد {int(diff)} دقيقة: {title}\nابتعد عن التداول")
                    last_sent_news.add(title)
                if -2 <= diff <= 2 and title + "_now" not in last_sent_news:
                    send(f"🔴 خبر الان: {title}")
                    last_sent_news.add(title + "_now")
        except Exception as e:
            print("news check error", e)

        # ذهب
        if df is not None and len(df) > 20:
            try:
                price = float(df["Close"].iloc[-1])
                support = float(df["Low"].tail(20).min())
                resistance = float(df["High"].tail(20).max())
                rsi = get_rsi(df)

                signal = None
                if rsi > 70 and price >= resistance * 0.998:
                    signal = f"🔴 بيع | ذهب {price:.2f}\nمقاومة {resistance:.2f} | RSI {rsi:.1f}\nستوب {price + 3:.2f} | هدف {price - 6:.2f}"
                elif rsi < 30 and price <= support * 1.002:
                    signal = f"🟢 شراء | ذهب {price:.2f}\nدعم {support:.2f} | RSI {rsi:.1f}\nستوب {price - 3:.2f} | هدف {price + 6:.2f}"

                if signal and signal != last_signal:
                    send(signal)
                    last_signal = signal
            except Exception as e:
                print("gold check error", e)

        # Heartbeat كل ساعة حتى لو فشل السعر
        if time.time() - last_heartbeat > 3600:
            send("مستني اشارة او خبر 💓")
            last_heartbeat = time.time()

        time.sleep(180)  # 3 دقايق

if __name__ == "__main__":
    main()

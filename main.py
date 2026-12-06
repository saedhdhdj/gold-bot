import yfinance as yf
import time
import requests
import pandas as pd
from datetime import datetime, timedelta, timezone

TOKEN = "9160883520:AAEtngxIVhNETE0C2xPANlbDFxYS2cbQBn0"
CHAT_ID = "9256773649"

def send(msg):
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except: pass

def get_data():
    df = yf.download("GC=F", period="2d", interval="5m", progress=False)
    if df.empty: return None
    if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
    return df

def get_rsi(df, period=14):
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def get_news():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        r = requests.get(url, timeout=10).json()
        return r
    except:
        return []

sent_news_20 = set()
sent_news_0 = set()

def check_news():
    news = get_news()
    now = datetime.now(timezone.utc)
    for n in news:
        if n.get('impact') != 'High': continue
        try:
            t = datetime.fromisoformat(n['date'].replace('Z','+00:00'))
        except: continue
        diff = (t - now).total_seconds() / 60
        title = n.get('title','')
        currency = n.get('currency','')
        key = title + str(t)
        # تنبيه قبل 20 دقيقة
        if 19 < diff < 21 and key not in sent_news_20:
            sent_news_20.add(key)
            send(f"⚠️ تحذير خبر بعد 20 دقيقة\n\n📰 {title} - {currency}\n🕐 الساعة: {t.strftime('%H:%M')} بتوقيت غرينتش\nاستعد، جهز حالك للدخول!")
        # تنبيه قبل ثواني - الدخول
        if -1 < diff < 1 and key not in sent_news_0:
            sent_news_0.add(key)
            send(f"🚨 الخبر هلاااا\n\n📰 {title} - {currency}\nالدخول حيكون قوي، جهز حالك!\nانتظر إشارة الدخول بعد الخبر بثواني.")

def check_gold():
    df = get_data()
    if df is None: return
    df['RSI'] = get_rsi(df)
    last = df.iloc[-1]
    price = float(last['Close'])
    rsi = float(last['RSI'])
    
    # مقاومة ودعم فريش - أعلى وأدنى 20 شمعة
    resistance = float(df['High'].tail(20).max())
    support = float(df['Low'].tail(20).min())

    # هبوط: RSI فوق 75 + قريب من مقاومة
    if rsi > 75 and price >= resistance * 0.999:
        entry = price
        tp = entry - (entry * 0.002)  # هدف 0.2%
        sl = resistance + 2
        send(f"🔴 إشارة هبوط - فريم 5د\n\nالسعر: {entry:.2f}\nRSI: {rsi:.1f} فوق 75\nالمقاومة: {resistance:.2f} فريش\n\n🎯 الدخول: {entry:.2f}\n✅ الهدف: {tp:.2f}\n🛑 الستوب: {sl:.2f}")

    # صعود: RSI تحت 25 + قريب من دعم
    if rsi < 25 and price <= support * 1.001:
        entry = price
        tp = entry + (entry * 0.002)
        sl = support - 2
        send(f"🟢 إشارة صعود - فريم 5د\n\nالسعر: {entry:.2f}\nRSI: {rsi:.1f} تحت 25\nالدعم: {support:.2f} فريش\n\n🎯 الدخول: {entry:.2f}\n✅ الهدف: {tp:.2f}\n🛑 الستوب: {sl:.2f}")

send("✅ البوت الجديد اشتغل - فحص كل 3 دقايق + تنبيه أخبار قبل 20 دقيقة")

last_heartbeat = 0
while True:
    try:
        check_gold()
        check_news()
        now_ts = time.time()
        if now_ts - last_heartbeat > 3600:
            last_heartbeat = now_ts
            df = get_data()
            if df is not None:
                price_now = float(df.iloc[-1]['Close'])
                send(f"💓 البوت شغال\nالسعر هلا: {price_now:.2f}\nمستني إشارة أو خبر...")
    except Exception as e:
        print(e)
    time.sleep(180)

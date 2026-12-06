import os, time, requests, yfinance as yf, pandas as pd
from datetime import datetime, timedelta, timezone

TOKEN = os.getenv("9160883520:AAEtngxIVhNETE0C2xPANlbDFxYS2cbQBn0")
CHAT_ID = os.getenv("9256773649")

sent_zones = set()
sent_news = set()

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(e)

def get_rsi(prices, period=14):
    delta = prices.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def find_fresh_zones(df, tf_name):
    # نلاقي القيعان والقمم القوية = دعم ومقاومة
    zones = []
    try:
        close = df['Close']
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        low = df['Low']
        if isinstance(low, pd.DataFrame):
            low = low.iloc[:, 0]
        high = df['High']
        if isinstance(high, pd.DataFrame):
            high = high.iloc[:, 0]
        # اخر 100 شمعة
        for i in range(20, len(close)-2):
            # قاع قوي = دعم فريش
            if low.iloc[i] < low.iloc[i-1] and low.iloc[i] < low.iloc[i+1] and low.iloc[i] < low.iloc[i-2] and low.iloc[i] < low.iloc[i+2]:
                zone_price = float(low.iloc[i])
                # هل السعر رجعلها بعدين؟ لو رجع مش فريش
                touched = False
                for j in range(i+3, len(close)):
                    if float(low.iloc[j]) <= zone_price + 1:
                        touched = True
                        break
                if not touched:
                    zones.append(("دعم", zone_price, tf_name))
            # قمة قوية = مقاومة فريش
            if high.iloc[i] > high.iloc[i-1] and high.iloc[i] > high.iloc[i+1] and high.iloc[i] > high.iloc[i-2] and high.iloc[i] > high.iloc[i+2]:
                zone_price = float(high.iloc[i])
                touched = False
                for j in range(i+3, len(close)):
                    if float(high.iloc[j]) >= zone_price - 1:
                        touched = True
                        break
                if not touched:
                    zones.append(("مقاومة", zone_price, tf_name))
    except Exception as e:
        print(f"Zone error {tf_name}: {e}")
    return zones

def check_gold():
    try:
        all_zones = []
        # نفحص كل الفريمات
        for interval, tf in [("15m","15د"),("30m","30د"),("1h","1س"),("4h","4س"),("1d","يوم")]:
            period = "5d" if interval in ["15m","30m"] else "1mo" if interval in ["1h","4h"] else "6mo"
            df = yf.download("GC=F", period=period, interval=interval, progress=False)
            if df.empty: continue
            all_zones += find_fresh_zones(df, tf)

        df15 = yf.download("GC=F", period="2d", interval="15m", progress=False)
        close = df15['Close']
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        price = float(close.iloc[-1])
        rsi = float(get_rsi(close).iloc[-1])

        # فحص القرب من المناطق الفريش - قبل 5 دولار
        for typ, zprice, tf in all_zones:
            key = f"{typ}-{round(zprice)}-{tf}"
            if key in sent_zones: continue
            dist = abs(price - zprice)
            if dist <= 5:
                if typ == "دعم":
                    send(f"⚠️ <b>اقتربت من دعم فريش!</b>\n\n🕐 الفريم: {tf}\n💰 سعر الدعم: {zprice:.2f}\n📍 سعرك الحالي: {price:.2f}\n📏 باقي: {dist:.2f} دولار\n📈 RSI: {rsi:.1f}\n\n✅ استعد للشراء من هاي المنطقة - أول لمسة فريش\n⏳ لا تدخل قبل ما يبين ردة فعل")
                else:
                    send(f"⚠️ <b>اقتربت من مقاومة فريش!</b>\n\n🕐 الفريم: {tf}\n💰 سعر المقاومة: {zprice:.2f}\n📍 سعرك الحالي: {price:.2f}\n📏 باقي: {dist:.2f} دولار\n📈 RSI: {rsi:.1f}\n\n✅ استعد للبيع من هاي المنطقة - أول لمسة فريش")
                sent_zones.add(key)

        # تحديث كل ساعة بس عشان ما يزعجك
        now_min = datetime.now().minute
        if now_min == 0:
            send(f"📊 <b>تحديث الذهب</b>\n💰 السعر: {price:.2f}\n📈 RSI: {rsi:.1f}\n🔍 مناطق فريش مراقبة: {len(all_zones)} منطقة")
    except Exception as e:
        print(f"Gold error: {e}")

def check_news():
    try:
        # اخبار الاسبوع من Forex Factory
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=10)
        events = r.json()
        now = datetime.now(timezone.utc)
        for ev in events:
            if ev.get("country") not in ["USD","ALL"]: continue
            if ev.get("impact") != "High": continue
            date_str = ev.get("date")
            if not date_str: continue
            ev_time = datetime.fromisoformat(date_str.replace("Z","+00:00"))
            diff = (ev_time - now).total_seconds() / 60
            key = ev.get("title","")+date_str
            # تنبيه قبل 20 دقيقة
            if 15 <= diff <= 25 and key not in sent_news:
                sent_news.add(key)
                title = ev.get("title","")
                forecast = ev.get("forecast","")
                previous = ev.get("previous","")
                # توقع بسيط: لو التوقع اعلى من السابق = ايجابي للدولار = سلبي للذهب
                try:
                    f = float(str(forecast).replace("%","").replace("K","").replace("M",""))
                    p = float(str(previous).replace("%","").replace("K","").replace("M",""))
                    if f > p:
                        impact_gold = "🔴 سلبي للذهب - الدولار قوي - توقع هبوط الذهب"
                        advice = "⛔ لا تشتري قبل الخبر - استنى البيع من مقاومة"
                    elif f < p:
                        impact_gold = "🟢 ايجابي للذهب - الدولار ضعيف - توقع صعود الذهب"
                        advice = "✅ جهز نفسك للشراء من دعم فريش بعد الخبر"
                    else:
                        impact_gold = "⚪ محايد"
                        advice = "⏳ لا تدخل قبل الخبر"
                except:
                    impact_gold = "⚪ انتظر نتيجة الخبر"
                    advice = "⏳ لا تدخل قبل الخبر"
                send(f"📰 <b>خبر مهم بعد 20 دقيقة!</b>\n\n🇺🇸 الخبر: {title}\n🕐 الوقت: {ev_time.strftime('%H:%M')} UTC\n📊 التوقع: {forecast} | السابق: {previous}\n\n{impact_gold}\n{advice}")
    except Exception as e:
        print(f"News error: {e}")

if __name__ == "__main__":
    send("✅ البوت الجديد اشتغل!\n🔍 يراقب دعم ومقاومة فريش - 15د / 30د / 1س / 4س / يوم\n⚠️ ينبهك قبل 5 دولار\n📰 ينبهك قبل الاخبار بـ 20 دقيقة\n⏰ فحص كل دقيقة")
    while True:
        check_gold()
        check_news()
        time.sleep(60)

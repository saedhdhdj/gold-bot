import time, requests

def get_gold():
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=10)
        return r.json()['items'][0]['curr'] + ' ' + str(r.json()['items'][0]['xauPrice'])
    except Exception as e:
        return f"Error: {e}"

print("GOLD-BOT started...")
while True:
    price = get_gold()
    print(f"GOLD: {price}", flush=True)
    time.sleep(60)

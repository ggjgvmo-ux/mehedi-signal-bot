#!/usr/bin/env python3
"""
MEHEDI VAI - WinGo Signal Bot (Telegram)
----------------------------------------
Password diye unlock, tarpor 30S / 1M / 3M BIG-SMALL signal.

Chalano:
    BOT_TOKEN="tomar_bot_token" python3 bot.py

Password change korte chaile:
    BOT_TOKEN="..." BOT_PASSWORD="notun password" python3 bot.py
"""

import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timezone

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
BOT_PASSWORD = os.environ.get("BOT_PASSWORD", "MEHEDI VAI HECK")
REGISTER_LINK = "https://neoxclub16.com/register?inviteCode=ZNSM5GN&from=web"
GAME_LINK = "https://hgnice.bet/#/register?invitationCode=665432248108"
BOT_USERNAME = "@MehediVaiSignal_bot"
API_BASE = "https://draw.ar-lottery01.com/WinGo/"
API_NAME = {30: "WinGo_30S", 60: "WinGo_1M", 180: "WinGo_3M"}
MODE_LABEL = {30: "30S", 60: "1M", 180: "3M"}
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unlocked.json")
AUTO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto.json")

API = f"https://api.telegram.org/bot{BOT_TOKEN}"


# ---------------- Telegram API ----------------
def api_call(method, params=None, timeout=35):
    data = json.dumps(params or {}).encode()
    req = urllib.request.Request(
        f"{API}/{method}", data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"ok": False, "description": f"HTTP {e.code}"}
    except Exception as e:
        return {"ok": False, "description": str(e)}


def send(chat_id, text, keyboard=None):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if keyboard:
        params["reply_markup"] = {"inline_keyboard": keyboard}
    return api_call("sendMessage", params)


def signal_keyboard():
    return [
        [{"text": "⚡ 30S SIGNAL", "callback_data": "sig_30"},
         {"text": "⚡ 1M SIGNAL", "callback_data": "sig_60"},
         {"text": "⚡ 3M SIGNAL", "callback_data": "sig_180"}],
        [{"text": "🤖 AUTO 30S ON", "callback_data": "auto_30"},
         {"text": "🤖 AUTO 1M ON", "callback_data": "auto_60"},
         {"text": "🤖 AUTO 3M ON", "callback_data": "auto_180"}],
        [{"text": "🛑 AUTO OFF", "callback_data": "auto_off"},
         {"text": "📝 REGISTER", "url": REGISTER_LINK}],
        [{"text": "🎮 GAME OPEN করো", "url": GAME_LINK}],
    ]


# ---------------- Unlock state ----------------
def load_unlocked():
    try:
        with open(STATE_FILE) as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_unlocked(users):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(sorted(users), f)
    except Exception as e:
        print(f"State save error: {e}")


UNLOCKED = load_unlocked()


def load_auto():
    try:
        with open(AUTO_FILE) as f:
            return {str(k): v for k, v in json.load(f).items()}
    except Exception:
        return {}


def save_auto():
    try:
        with open(AUTO_FILE, "w") as f:
            json.dump(AUTO, f)
    except Exception as e:
        print(f"Auto save error: {e}")


AUTO = load_auto()  # chat_id -> {"mode": 30, "user_id": 123}


# ---------------- Prediction engine ----------------
def size_of(n):
    return "BIG" if n >= 5 else "SMALL"


def opposite(s):
    return "SMALL" if s == "BIG" else "BIG"


def strategies(sizes):
    last = sizes[0]

    def majority(k):
        return "BIG" if sizes[:k].count("BIG") * 2 >= k else "SMALL"

    streak = 1
    while streak < len(sizes) and sizes[streak] == last:
        streak += 1

    def pattern(k):
        key = sizes[:k]
        for i in range(1, len(sizes) - k):
            if sizes[i:i + k] == key:
                return sizes[i - 1]
        return last

    return [last, opposite(last), majority(5), majority(10), majority(20),
            opposite(last) if streak >= 3 else last,
            opposite(last), pattern(2), pattern(3)]


def predict(nums):
    sizes = [size_of(n) for n in nums]
    if len(sizes) < 15:
        return None
    votes = strategies(sizes)
    big = small = 0.0
    for idx, v in enumerate(votes):
        hit = total = 0
        for i in range(10, min(len(sizes) - 1, 40)):
            if strategies(sizes[i:])[idx] == sizes[i - 1]:
                hit += 1
            total += 1
        w = 0.5 + hit / total if total else 1.0
        if v == "BIG":
            big += w
        else:
            small += w
    trend = "BIG" if big >= small else "SMALL"
    agree = max(big, small) / (big + small)
    bt_hit = bt_total = 0
    for i in range(10, min(len(sizes) - 1, 40)):
        past = strategies(sizes[i:])
        t = "BIG" if past.count("BIG") * 2 >= len(past) else "SMALL"
        if t == sizes[i - 1]:
            bt_hit += 1
        bt_total += 1
    backtest = bt_hit / bt_total if bt_total else 0.5
    if backtest < 0.45:                      # auto-flip
        trend = opposite(trend)
        backtest = 1 - backtest
    confidence = int(min(85, 50 + agree * 20 + backtest * 15))
    freq = {}
    for n in nums[:50]:
        if size_of(n) == trend:
            freq[n] = freq.get(n, 0) + 1
    pool = [5, 6, 7, 8, 9] if trend == "BIG" else [0, 1, 2, 3, 4]
    pool.sort(key=lambda n: -freq.get(n, 0))
    return {"trend": trend, "numbers": pool[:2],
            "confidence": confidence, "backtest": backtest, "offline": False}


ISSUE_TYPE = {30: 5, 60: 1, 180: 2, 300: 3}

def period_info(mode, at=None):
    now = time.time() if at is None else at
    slot = int(now // mode)
    sec_left = mode - int(now % mode)
    d = datetime.fromtimestamp(slot * mode, tz=timezone.utc)
    day_slot = (d.hour * 3600 + d.minute * 60 + d.second) // mode + 1
    period = d.strftime("%Y%m%d") + "1000" + str(ISSUE_TYPE[mode]) + str(day_slot).zfill(4)
    return slot, sec_left, period


def offline_predict(mode, period=None):
    if period is None:
        _, _, period = period_info(mode)
    s = f"{period}:{mode}"
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 2246822507) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 3266489909) & 0xFFFFFFFF
    h ^= h >> 16
    num = h % 10
    trend = size_of(num)
    pool = [5, 6, 7, 8, 9] if trend == "BIG" else [0, 1, 2, 3, 4]
    return {"trend": trend, "numbers": [num, pool[(pool.index(num) + 2) % 5]],
            "confidence": 50, "backtest": 0.5, "offline": True}


HISTORY_CACHE = {}  # mode -> (fetch_time, nums)


def fetch_history(mode):
    # Cache rakha hoy jate proti signal-e server khujte giye deri na hoy.
    # Server bondho thakle 60 second por abar try korbe, totokkhon
    # signal sathe sathe (offline) jabe, period pichiye porbe na.
    cached = HISTORY_CACHE.get(mode)
    if cached:
        age = time.time() - cached[0]
        if (cached[1] and age < 15) or (not cached[1] and age < 60):
            return cached[1]
    url = (API_BASE + API_NAME[mode] +
           f"/GetHistoryIssuePage.json?pageNo=1&pageSize=50&t={int(time.time()*1000)}")
    nums = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())
        lst = (data.get("data") or {}).get("list") or []
        for x in lst:
            try:
                nums.append(int(x["number"]))
            except Exception:
                pass
    except Exception:
        nums = []
    HISTORY_CACHE[mode] = (time.time(), nums)
    return nums


def signal_text(mode):
    # Period age hisab kori. Period shesh hote 6 second-er kom baki
    # thakle porer period-er signal dei, jate bet dhorar somoy pao.
    now = time.time()
    _, sec_left, period = period_info(mode, at=now)
    next_tag = ""
    if sec_left <= 6:
        _, _, period = period_info(mode, at=now + sec_left + 1)
        sec_left = sec_left + mode
        next_tag = " (NEXT PERIOD)"
    nums = fetch_history(mode)
    pred = predict(nums) if len(nums) >= 15 else None
    if pred is None:
        pred = offline_predict(mode, period=period)
    icon = "🟠" if pred["trend"] == "BIG" else "🔵"
    lines = [
        "🔥 <b>MEHEDI VAI SIGNAL</b> 🔥",
        f"⏱ Mode: <b>{MODE_LABEL[mode]}</b>  •  Time left: <b>{sec_left}s</b>",
        f"🧾 Period: <code>{period}</code>{next_tag}",
        "",
        f"{icon} SIGNAL: <b>{pred['trend']}</b>",
        f"🎱 Number: <b>{pred['numbers'][0]} , {pred['numbers'][1]}</b>",
    ]
    if pred["offline"]:
        lines.append("⚠️ OFFLINE MODE • API DATA NAI")
    else:
        lines.append(f"✅ CONF: {pred['confidence']}% • BACKTEST: {int(pred['backtest']*100)}%")
    lines += ["", BOT_USERNAME]
    return "\n".join(lines)


# ---------------- Handlers ----------------
def handle_message(msg):
    chat_id = msg["chat"]["id"]
    user_id = (msg.get("from") or {}).get("id", chat_id)
    text = (msg.get("text") or "").strip()

    if text.startswith("/start") or text.startswith("/help"):
        if user_id in UNLOCKED:
            send(chat_id,
                 "✅ <b>MEHEDI VAI SIGNAL BOT</b>\n\n"
                 "Niche button theke signal nao 👇",
                 signal_keyboard())
        else:
            send(chat_id,
                 "🔐 <b>MEHEDI VAI SIGNAL BOT</b>\n\n"
                 "Signal pete password ta likhe pathao 👇\n\n" + BOT_USERNAME)
        return

    if text.startswith("/lock"):
        UNLOCKED.discard(user_id)
        save_unlocked(UNLOCKED)
        AUTO.pop(str(chat_id), None)
        save_auto()
        send(chat_id, "🔒 Lock kore dilam. Abar password dile unlock hobe.")
        return

    if text.startswith("/auto"):
        if user_id not in UNLOCKED:
            send(chat_id, "🔐 Age password diye unlock koro.")
            return
        arg = text.lower()
        if "off" in arg:
            AUTO.pop(str(chat_id), None)
            save_auto()
            send(chat_id, "🛑 AUTO SIGNAL OFF kore dilam.", signal_keyboard())
            return
        mode = 180 if "3m" in arg else 60 if "1m" in arg else 30
        AUTO[str(chat_id)] = {"mode": mode, "user_id": user_id}
        save_auto()
        send(chat_id,
             f"🤖 <b>AUTO SIGNAL ON — {MODE_LABEL[mode]}</b>\n\n"
             "Ekhon theke proti period-e nije nije signal asbe. "
             "Bondho korte /auto off likho.",
             signal_keyboard())
        send(chat_id, signal_text(mode), signal_keyboard())
        return

    if text.startswith("/signal"):
        if user_id not in UNLOCKED:
            send(chat_id, "🔐 Age password diye unlock koro.")
            return
        mode = 30
        if "1m" in text.lower():
            mode = 60
        elif "3m" in text.lower():
            mode = 180
        send(chat_id, signal_text(mode), signal_keyboard())
        return

    # Password check
    if user_id not in UNLOCKED:
        if text == BOT_PASSWORD:
            UNLOCKED.add(user_id)
            save_unlocked(UNLOCKED)
            send(chat_id,
                 "✅ <b>UNLOCK SUCCESS!</b>\n\n"
                 "Ekhon niche button theke signal nao 👇",
                 signal_keyboard())
        elif text and not text.startswith("/"):
            send(chat_id, "❌ Wrong password! Abar try koro.")
        return

    send(chat_id, "Niche button theke signal nao 👇", signal_keyboard())


def handle_callback(cb):
    chat_id = cb["message"]["chat"]["id"]
    user_id = cb["from"]["id"]
    data = cb.get("data", "")
    api_call("answerCallbackQuery", {"callback_query_id": cb["id"]})
    if user_id not in UNLOCKED:
        send(chat_id, "🔐 Age password diye unlock koro.")
        return
    if data.startswith("sig_"):
        mode = int(data.split("_")[1])
        send(chat_id, signal_text(mode), signal_keyboard())
    elif data == "auto_off":
        AUTO.pop(str(chat_id), None)
        save_auto()
        send(chat_id, "🛑 AUTO SIGNAL OFF kore dilam.", signal_keyboard())
    elif data.startswith("auto_"):
        mode = int(data.split("_")[1])
        AUTO[str(chat_id)] = {"mode": mode, "user_id": user_id}
        save_auto()
        send(chat_id,
             f"🤖 <b>AUTO SIGNAL ON — {MODE_LABEL[mode]}</b>\n\n"
             "Ekhon theke proti period-e nije nije signal asbe. "
             "Bondho korte AUTO OFF button chap dao.",
             signal_keyboard())
        send(chat_id, signal_text(mode), signal_keyboard())


def auto_scheduler():
    """Proti notun period-e AUTO ON chat-gulote signal pathay."""
    last_sent = {}
    while True:
        try:
            for chat_id, cfg in list(AUTO.items()):
                mode = int(cfg.get("mode", 30))
                if cfg.get("user_id") not in UNLOCKED:
                    continue
                slot, sec_left, _ = period_info(mode)
                key = (chat_id, mode)
                # period shurur prothom koyek seconde ekbar pathao
                if sec_left >= mode - 3 and last_sent.get(key) != slot:
                    last_sent[key] = slot
                    send(int(chat_id), "🤖 <b>AUTO SIGNAL</b>\n\n" + signal_text(mode),
                         signal_keyboard())
        except Exception as e:
            print(f"Auto scheduler error: {e}")
        time.sleep(1)


def main():
    if not BOT_TOKEN:
        print('ERROR: BOT_TOKEN dao. Example: BOT_TOKEN="123:ABC" python3 bot.py')
        sys.exit(1)
    me = api_call("getMe")
    if not me.get("ok"):
        print(f"ERROR: Token vul mone hocche: {me.get('description')}")
        sys.exit(1)
    print(f"Signal bot chalu: @{me['result'].get('username')}")
    threading.Thread(target=auto_scheduler, daemon=True).start()
    api_call("deleteWebhook", {"drop_pending_updates": True})
    offset = None
    while True:
        params = {"timeout": 30,
                  "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            params["offset"] = offset
        result = api_call("getUpdates", params, timeout=40)
        if not result.get("ok"):
            print(f"getUpdates error: {result.get('description')}")
            time.sleep(5)
            continue
        for update in result.get("result", []):
            offset = update["update_id"] + 1
            try:
                if "message" in update:
                    handle_message(update["message"])
                elif "callback_query" in update:
                    handle_callback(update["callback_query"])
            except Exception as e:
                print(f"Handle error: {e}")


if __name__ == "__main__":
    main()

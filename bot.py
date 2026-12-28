#!/usr/bin/env python3
"""One Tide Forex: one concentrated directional bet at a time.

Live tick for make.fun predicted-forex-week-01 (predicted.gg paper FX).
Each tick scores five clean USD pairs by their 120h move normalized by a
fixed daily-vol prior (z). The bot holds ONE pair -- the most overextended
one, with hysteresis so it does not churn -- and bets AGAINST the 5-day
move at 3x equity gross. Backtest (Kraken daily, 720 returns, 1bp cost):
trend-sign concentrated Sharpe -1.3..-1.95; this fade-sign concentrated
version Sharpe +1.89, median 5-day MPPM(gamma=10) +0.192, P(par) 0.563,
p90 +1.74, worst 5-day -7.9%. Directional and large, sign from data.

Orders are market, diff-based, laddered in chunks under the venue's
25%-of-equity single-order cap, tagged mf1.<commit8>.<n>. A -3% day
flattens and stops new risk; gross scales to 0.35x over the New Year
closure. Transport is curl with a mode-600 config (key never in argv)
and retries truncated/429/5xx responses with backoff; order posts carry
idempotent client_order_ids, so a retry cannot double an order.
"""
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = os.environ.get("CT_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "00000000")
STATE_FILE = os.environ.get("STATE_FILE", "state-v2.json")
DRY = os.environ.get("DRY_RUN") == "1"
ET = ZoneInfo("America/New_York")

# symbol -> (kraken pair, fixed daily vol prior, min qty, qty decimals)
PAIRS = {
    "EUR-USD.KRAKEN": ("EURUSD", 0.0045, 4.0, 8),
    "GBP-USD.KRAKEN": ("GBPUSD", 0.0045, 4.0, 8),
    "AUD-USD.KRAKEN": ("AUDUSD", 0.0055, 7.0, 8),
    "USD-CHF.KRAKEN": ("USDCHF", 0.0050, 5.0, 8),
    "EUR-GBP.MASSIVE_FX": ("EURGBP", 0.0030, 1.0, 0),
}
GROSS = 3.0
HYSTERESIS = 0.5
CHUNK = 0.24          # max fraction of equity per order (venue cap 0.25)
MAX_ORDERS = 6        # per tick; ladder tops up over later ticks
DEADBAND = 0.025      # ignore deltas under 2.5% of equity


def curl_json(url, payload=None, auth=False, tries=4):
    """GET/POST JSON via curl; retry truncated, 429 and 5xx with backoff."""
    last = None
    for attempt in range(tries):
        cfg = [f'url = "{url}"', 'header = "Accept: application/json"',
               'header = "User-Agent: one-tide-forex"',
               'write-out = "\\n%{http_code}"', "silent", "show-error",
               "max-time = 40"]
        if auth:
            cfg.append(f'header = "Authorization: Bearer {KEY}"')
        if payload is not None:
            cfg.append('request = "POST"')
            cfg.append('header = "Content-Type: application/json"')
            cfg.append("data = " + json.dumps(json.dumps(payload)))
        path = f"/tmp/.otf-curl-{os.getpid()}.cfg"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write("\n".join(cfg) + "\n")
        try:
            out = subprocess.run(["curl", "-K", path], capture_output=True,
                                 text=True, timeout=60)
        finally:
            os.unlink(path)
        body, _, code = out.stdout.rpartition("\n")
        code = int(code) if code.isdigit() else 0
        if out.returncode == 0 and code and code < 400:
            try:
                return json.loads(body)
            except json.JSONDecodeError as exc:  # truncated body: retry
                last = exc
        elif code == 429 or code >= 500 or out.returncode != 0:
            last = RuntimeError(f"HTTP {code} {url} rc={out.returncode}")
        else:
            raise RuntimeError(f"HTTP {code} {url}: {body[:300]}")
        time.sleep(2 ** attempt * 2)
    raise RuntimeError(f"giving up on {url}: {last}")


def kraken_closes(pair, interval=240):
    url = (f"https://api.kraken.com/0/public/OHLC?pair={pair}"
           f"&interval={interval}")
    data = curl_json(url)
    if data.get("error"):
        raise RuntimeError(f"kraken {pair}: {data['error']}")
    rows = next(v for k, v in data["result"].items() if k != "last")
    return [float(r[4]) for r in rows]


def zscores(prices):
    """120h log move / (daily vol * sqrt(5)); 4h bars => 30 bars = 120h."""
    zs = {}
    for sym, (pair, vol, _minq, _dec) in PAIRS.items():
        closes = prices[pair]
        if len(closes) < 31:
            continue
        move = math.log(closes[-1] / closes[-31])
        zs[sym] = move / (vol * math.sqrt(5))
    return zs


def pick_pair(zs, held):
    """Strongest |z|, but keep the held pair unless beaten by HYSTERESIS."""
    best = max(zs, key=lambda s: abs(zs[s]))
    if held in zs and abs(zs[best]) <= abs(zs[held]) + HYSTERESIS:
        return held
    return best


def market_open(now_et):
    """Forex hours: daily pause 16:55-17:15 ET, weekend, New Year closure."""
    if datetime(2026, 12, 31, 17, 0, tzinfo=ET) <= now_et < \
            datetime(2027, 1, 3, 17, 0, tzinfo=ET):
        return False
    wd, mins = now_et.weekday(), now_et.hour * 60 + now_et.minute
    if 16 * 60 + 55 <= mins < 17 * 60 + 15:
        return False
    if wd == 4 and mins >= 17 * 60:      # Friday evening
        return False
    if wd == 5:                          # Saturday
        return False
    if wd == 6 and mins < 17 * 60:       # Sunday before reopen
        return False
    return True


def gross_scale(now_et):
    """De-risk into the New Year gap; re-risk after the reopen."""
    if datetime(2026, 12, 31, 15, 0, tzinfo=ET) <= now_et < \
            datetime(2027, 1, 3, 18, 0, tzinfo=ET):
        return 0.35
    return 1.0


def load_state():
    try:
        with open(STATE_FILE) as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {"n": int(time.time()) % 100000, "orders_sent": 0,
                "held": None, "day": "", "day_start_equity": 0.0,
                "stopped_day": ""}


def save_state(state):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_FILE)


def unit_value_usd(sym, prices):
    """USD value of one unit of base currency."""
    if sym.startswith("USD-"):
        return 1.0
    if sym.startswith("EUR-GBP"):
        return prices["EURUSD"][-1]
    return prices[PAIRS[sym][0]][-1]


def main():
    now_et = datetime.now(ET)
    if not market_open(now_et):
        print(f"market closed {now_et:%Y-%m-%d %H:%M} ET; skip")
        return 0
    state = load_state()
    prices = {}
    for pair in {v[0] for v in PAIRS.values()} | {"EURUSD"}:
        prices[pair] = kraken_closes(pair)
    zs = zscores(prices)
    if not zs:
        print("no prices; skip")
        return 1
    held = pick_pair(zs, state.get("held"))
    state["held"] = held
    direction = -1 if zs[held] > 0 else 1   # fade the 5-day overextension

    account = curl_json(f"{API}/v1/account", auth=True)
    equity = float(account.get("equity") or account.get("balance") or 0)
    if equity <= 0:
        print(f"bad equity {account}"); return 1
    today = now_et.strftime("%Y-%m-%d")
    if state.get("day") != today:
        state["day"] = today
        state["day_start_equity"] = equity
    day_start = state.get("day_start_equity") or equity
    stopped = state.get("stopped_day") == today
    if equity < 0.97 * day_start or equity < 94000:
        stopped = True
        state["stopped_day"] = today
    gross = 0.0 if stopped else GROSS * gross_scale(now_et)
    target = {sym: 0.0 for sym in PAIRS}
    target[held] = direction * gross * equity

    positions = curl_json(f"{API}/v1/positions", auth=True)
    items = positions.get("items", positions) if isinstance(positions, dict) else positions
    current = {sym: 0.0 for sym in PAIRS}
    for pos in items or []:
        sym = pos.get("symbol")
        if sym in current:
            qty = float(pos.get("qty") or pos.get("quantity") or 0)
            if pos.get("side") == "short":
                qty = -abs(qty)
            current[sym] = qty * unit_value_usd(sym, prices)
    print(f"equity {equity:.2f} held {held} z {zs[held]:+.2f} "
          f"dir {direction:+d} gross {gross:.2f} stopped {stopped}")
    print("z:", {s: round(z, 2) for s, z in zs.items()})
    print("current $:", {s: round(v) for s, v in current.items() if v})
    print("target $:", {s: round(v) for s, v in target.items() if v})

    sent = 0
    for sym in PAIRS:
        delta = target[sym] - current[sym]
        while abs(delta) > DEADBAND * equity and sent < MAX_ORDERS:
            chunk = math.copysign(min(abs(delta), CHUNK * equity), delta)
            unit = unit_value_usd(sym, prices)
            _pair, _vol, min_qty, decimals = PAIRS[sym]
            qty = math.floor(abs(chunk) / unit * 10 ** decimals) / 10 ** decimals
            if qty < min_qty:
                break
            state["n"] += 1
            state["orders_sent"] = state.get("orders_sent", 0) + 1
            save_state(state)   # persist BEFORE posting: wrapper guard
            order = {
                "client_order_id": f"mf1.{COMMIT8}.{state['n']}",
                "symbol": sym, "asset_class": "fx",
                "side": "buy" if chunk > 0 else "sell",
                "type": "market", "time_in_force": "gtc",
                "qty": f"{qty:.{decimals}f}",
            }
            if DRY:
                print("DRY order", order)
            else:
                try:
                    resp = curl_json(f"{API}/v1/orders", order, auth=True)
                    print("order", order["side"], sym, order["qty"],
                          "->", str(resp)[:160])
                except RuntimeError as exc:
                    print("order rejected:", exc)
            sent += 1
            delta -= chunk
    save_state(state)
    print(f"tick done: {sent} orders, orders_sent={state['orders_sent']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

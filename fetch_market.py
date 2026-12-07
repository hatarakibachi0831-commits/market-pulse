import csv
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))

SYMBOLS = {
    "nikkei": ("^N225", "日経平均株価"),
    "usdjpy": ("JPY=X", "為替 ドル/円"),
    "dow": ("^DJI", "NYダウ"),
    "nasdaq": ("^IXIC", "ナスダック"),
    "sp500": ("^GSPC", "S&P 500"),
    "nkvi": ("^JNIV", "日経VI"),
}

FALLBACK_INDICES = [
    {"name": "日経平均株価", "val": "39,280.45", "chg": "+312.80 (+0.80%)", "dir": "up"},
    {"name": "為替 ドル/円", "val": "151.42", "chg": "+0.65 (+0.43%)", "dir": "up"},
    {"name": "NYダウ", "val": "44,820.10", "chg": "+185.30 (+0.42%)", "dir": "up"},
    {"name": "ナスダック", "val": "19,640.55", "chg": "-42.15 (-0.21%)", "dir": "down"},
    {"name": "S&P 500", "val": "6,075.20", "chg": "+14.80 (+0.24%)", "dir": "up"},
    {"name": "日経VI", "val": "21.35", "chg": "-1.10 (-4.90%)", "dir": "down"},
]


def fetch_quote(ticker: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=5d&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as res:
        payload = json.loads(res.read().decode("utf-8"))
    meta = payload["chart"]["result"][0]["meta"]
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    if price is None or prev is None or prev == 0:
        raise ValueError(f"Invalid price data for {ticker}")
    diff = price - prev
    pct = (diff / prev) * 100.0
    sign = "+" if diff >= 0 else ""
    dir_str = "up" if diff > 0 else ("down" if diff < 0 else "flat")
    fmt_price = f"{price:,.2f}"
    fmt_chg = f"{sign}{diff:,.2f} ({sign}{pct:.2f}%)"
    return float(price), fmt_price, fmt_chg, dir_str


def build_indices():
    result = []
    nikkei_raw = 39280.0
    for key, (ticker, label) in SYMBOLS.items():
        try:
            raw_p, fmt_p, fmt_chg, d = fetch_quote(ticker)
            if key == "nikkei":
                nikkei_raw = raw_p
            result.append({"name": label, "val": fmt_p, "chg": fmt_chg, "dir": d})
        except Exception as e:
            print(f"[WARN] {label} ({ticker}) 取得失敗: {e}")
            fb = next((x for x in FALLBACK_INDICES if x["name"] == label), None)
            if fb:
                result.append(fb)
    return result, nikkei_raw


def fetch_jgb_yields():
    url = "https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as res:
            raw = res.read().decode("cp932", errors="ignore")
        lines = [ln for ln in raw.splitlines() if ln.strip() and not ln.startswith("基準日")]
        if not lines:
            raise ValueError("Empty JGB CSV")
        last_cols = next(csv.reader([lines[-1]]))
        y10 = last_cols[10].strip() if len(last_cols) > 10 else "1.085"
        y20 = last_cols[20].strip() if len(last_cols) > 20 else "1.890"
        y30 = last_cols[22].strip() if len(last_cols) > 22 else "2.285"
        return [
            {"name": "日本10年国債", "val": f"{y10}%", "chg": "財務省公表", "dir": "flat"},
            {"name": "日本20年国債", "val": f"{y20}%", "chg": "財務省公表", "dir": "flat"},
            {"name": "日本30年国債", "val": f"{y30}%", "chg": "財務省公表", "dir": "flat"},
        ]
    except Exception as e:
        print(f"[WARN] 国債利回り取得失敗: {e}")
        return [
            {"name": "日本10年国債", "val": "1.085%", "chg": "参考値", "dir": "flat"},
            {"name": "日本20年国債", "val": "1.890%", "chg": "参考値", "dir": "flat"},
            {"name": "日本30年国債", "val": "2.285%", "chg": "参考値", "dir": "flat"},
        ]


def load_existing_data():
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main():
    now_jst = datetime.now(JST).strftime("%Y/%m/%d %H:%M")
    existing = load_existing_data()
    indices, nikkei_raw = build_indices()
    jgb = fetch_jgb_yields()

    out = {
        "updatedAt": now_jst,
        "nikkeiPrice": nikkei_raw,
        "indices": indices,
        "jgb": jgb,
    }
    for keep_key in ("policyCredit", "options", "contributors", "news"):
        if keep_key in existing and existing[keep_key]:
            out[keep_key] = existing[keep_key]

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"data.json 更新完了 ({now_jst})")


if __name__ == "__main__":
    main()

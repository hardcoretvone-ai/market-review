"""Выводит новости за последние 30 часов, курсы ЦБ и цены криптовалют. Нужен только Python 3.10+."""
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

MOSCOW = timezone(timedelta(hours=3))
FEEDS = {
    "DW: экономика": ("https://rss.dw.com/xml/rss-ru-eco", None),
    "Euronews: бизнес": ("https://ru.euronews.com/rss?level=theme&name=business", None),
    "The Bell": ("https://thebell.io/feed", None),
    "Новая газета Европа: экономика": ("https://novayagazeta.eu/feed/rss", "Ekonomika"),
    "Investing.com: экономика": ("https://ru.investing.com/rss/news_14.rss", None),
    "Bits.media: крипта": ("https://bits.media/rss2/", None),
    "Cointelegraph: крипта": ("https://ru.cointelegraph.com/rss", None),
    "Investing.com: крипта": ("https://ru.investing.com/rss/news_301.rss", None),
}
CBR = "https://www.cbr-xml-daily.ru/daily_json.js"
CRYPTO = ("https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&include_24hr_change=true"
          "&ids=bitcoin,ethereum,binancecoin,solana,ripple,the-open-network")
SPARE_CRYPTO = "https://api.coinpaprika.com/v1/tickers/"  # если CoinGecko не ответит
SPARE_COINS = ("btc-bitcoin", "eth-ethereum", "bnb-binance-coin", "sol-solana", "xrp-xrp",
               "toncoin-the-open-network")


def get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; market-review)"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read()


def when(text: str) -> datetime:
    try:
        moment = parsedate_to_datetime(text)
    except ValueError:
        moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def news(name: str, url: str, category: str | None) -> str:
    fresh = datetime.now(timezone.utc) - timedelta(hours=30)
    lines = [f"\n## {name}"]
    for item in ET.fromstring(get(url)).iter():
        if item.tag.rsplit("}")[-1] != "item":
            continue
        fields = {}
        for child in item:
            fields.setdefault(child.tag.rsplit("}")[-1], []).append((child.text or "").strip())
        date = (fields.get("pubDate") or fields.get("date") or [""])[0]
        if not date or when(date) < fresh:
            continue
        if category and not any(category in c for c in fields.get("category", [])):
            continue
        text = re.sub(r"<[^>]+>", " ", html.unescape(fields.get("description", [""])[0]))
        lines.append(f"- {when(date).astimezone(MOSCOW):%d.%m %H:%M} | {fields['title'][0]}"
                     f" | {' '.join(text.split())[:250]} | {fields['link'][0]}")
    return "\n".join(lines)


def currencies() -> str:
    data = json.loads(get(CBR))
    rows = [f"{c}: {v['Value'] / v['Nominal']:.2f} ₽ (было {v['Previous'] / v['Nominal']:.2f})"
            for c, v in data["Valute"].items() if c in ("USD", "EUR", "CNY")]
    return f"\n## Курсы ЦБ на {data['Date'][:10]}\n" + "\n".join(rows)


def crypto() -> str:
    try:
        rows = [(c, v["usd"], v["usd_24h_change"]) for c, v in json.loads(get(CRYPTO)).items()]
    except Exception:
        quotes = [(c, json.loads(get(SPARE_CRYPTO + c))["quotes"]["USD"]) for c in SPARE_COINS]
        rows = [(c, q["price"], q["percent_change_24h"]) for c, q in quotes]
    return "\n## Крипта, изменение за сутки\n" + "\n".join(
        f"{c}: ${usd:,.4g} ({change:+.1f}%)" if usd < 1000 else f"{c}: ${usd:,.0f} ({change:+.1f}%)"
        for c, usd, change in rows)


def safe(name, job, *args) -> str:
    try:
        return job(*args)
    except Exception as e:
        return f"\n## {name}: недоступно ({type(e).__name__}: {str(e)[:80]})"


if __name__ == "__main__":
    print("Дата обзора:", datetime.now(MOSCOW).date())
    with ThreadPoolExecutor(12) as pool:
        jobs = [pool.submit(safe, name, news, name, *feed) for name, feed in FEEDS.items()]
        jobs += [pool.submit(safe, "Курсы ЦБ", currencies), pool.submit(safe, "Крипта", crypto)]
        for job in jobs:
            print(job.result())

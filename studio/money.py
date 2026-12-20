"""Live exchange rates for the currency / economy series (free, no key: ExchangeRate-API open access,
https://www.exchangerate-api.com - attribution is added to the caption).

The rates are written into the article text as one clear sentence, so the fact-check can prove every number the
script uses, and the video always says which DATE the rate is from (rates change every day)."""
import re

import requests

from .util import log

CODES = {
    "Indian rupee": "INR", "Kuwaiti dinar": "KWD", "Bahraini dinar": "BHD", "Omani rial": "OMR",
    "Jordanian dinar": "JOD", "Pound sterling": "GBP", "Euro": "EUR", "Swiss franc": "CHF", "Japanese yen": "JPY",
    "Renminbi": "CNY", "Singapore dollar": "SGD", "Bangladeshi taka": "BDT", "Nepalese rupee": "NPR",
    "Sri Lankan rupee": "LKR", "Pakistani rupee": "PKR", "Bhutanese ngultrum": "BTN", "Maldivian rufiyaa": "MVR",
    "United Arab Emirates dirham": "AED", "Saudi riyal": "SAR", "Qatari riyal": "QAR", "South Korean won": "KRW",
    "Indonesian rupiah": "IDR", "Vietnamese đồng": "VND", "Thai baht": "THB", "Malaysian ringgit": "MYR",
    "Australian dollar": "AUD", "Canadian dollar": "CAD", "Norwegian krone": "NOK", "Swedish krona": "SEK",
    "Russian ruble": "RUB", "Brazilian real": "BRL", "South African rand": "ZAR", "Mexican peso": "MXN",
    "Turkish lira": "TRY", "Egyptian pound": "EGP", "Nigerian naira": "NGN", "Kenyan shilling": "KES",
    "Hong Kong dollar": "HKD", "New Zealand dollar": "NZD", "Cayman Islands dollar": "KYD",
    "Economy of Japan": "JPY", "Economy of South Korea": "KRW", "Economy of Singapore": "SGD",
    "Economy of Bangladesh": "BDT", "Economy of the United Arab Emirates": "AED", "Economy of Vietnam": "VND",
    "Economy of Ireland": "EUR", "Economy of Norway": "NOK", "Economy of India": "INR", "Economy of China": "CNY",
    "Economy of Indonesia": "IDR", "Economy of Switzerland": "CHF", "Economy of Germany": "EUR",
    "Economy of Kuwait": "KWD", "Economy of Qatar": "QAR", "Economy of Australia": "AUD", "Economy of Brazil": "BRL",
}


def _fmt(x):
    if x >= 100:
        return f"{x:,.0f}"
    if x >= 1:
        return f"{x:.2f}"
    return f"{x:.4f}"


def guess_code(article):
    if article["title"] in CODES:
        return CODES[article["title"]]
    m = re.search(r"ISO 4217[^.]{0,60}?\b([A-Z]{3})\b", article["text"])
    return m.group(1) if m else None


def add_live_rate(article):
    code = guess_code(article)
    if not code:
        return article
    try:
        js = requests.get("https://open.er-api.com/v6/latest/USD", timeout=20).json()
        rates = js["rates"]
        if code not in rates:
            return article
        date = (js.get("time_last_update_utc") or "")[5:16].strip()            # e.g. "21 Dec 2026"
        usd = rates[code]
        inr = rates["INR"] / usd
        line = (f"Live exchange rate on {date} (ExchangeRate-API): 1 US dollar = {_fmt(usd)} {code}. "
                f"1 {code} = {_fmt(1 / usd)} US dollars. 1 {code} = {_fmt(inr)} Indian rupees.")
        article["text"] = line + "\n\n" + article["text"]
        article["live_rate"] = {"code": code, "date": date, "usd": usd, "line": line}
        log(f"  live rate: {line}")
    except Exception as e:
        log(f"  live rate unavailable: {e}")
    return article

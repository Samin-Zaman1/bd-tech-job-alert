"""Salary text: formatting a range, and an approximate USD-per-year figure for sorting by pay."""

import logging
import re

log = logging.getLogger(__name__)


def salary_text(lo, hi, currency="", period=""):
    if not lo and not hi:
        return ""
    rng = f"{int(lo):,}–{int(hi):,}" if lo and hi and lo != hi else f"{int(lo or hi):,}"
    return f"{currency or ''} {rng}{f' / {period}' if period else ''}".strip()


def salary_range(salary):
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", (salary or "").replace(",", ""))]
    return (min(nums), max(nums)) if nums else None


# Approximate rates to USD, only for ordering jobs by salary across currencies.
_USD_RATE = {"USD": 1, "EUR": 1.08, "GBP": 1.27, "CHF": 1.12, "CAD": 0.73, "AUD": 0.66, "NZD": 0.6, "SGD": 0.74,
             "AED": 0.27, "SEK": 0.095, "NOK": 0.093, "DKK": 0.145, "PLN": 0.25, "CZK": 0.043, "RON": 0.22,
             "BRL": 0.18, "MXN": 0.055, "INR": 0.012, "PKR": 0.0036, "PHP": 0.017, "MYR": 0.22, "JPY": 0.0067,
             "BDT": 0.0082}
_PER_YEAR = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1, "annual": 1}


def salary_usd(salary, region="bd"):
    """The top of a salary range as USD per year (approximate), or None when it gives no amount or an
    unknown currency. Taka amounts with no period are monthly, as Bdjobs lists them; other currencies
    with no period are yearly. A bare number counts as taka on the Bangladesh board."""
    rng = salary_range(salary)
    if not rng or not rng[1]:
        return None
    s = salary.lower()
    if re.search(r"\btk\b|৳|\bbdt\b|taka", s) or (region == "bd" and not re.search(r"[a-z$€£]{1,3}\s*\d", s)):
        currency = "BDT"
    elif "$" in s:
        currency = "USD"
    elif "€" in s or "£" in s:
        currency = "EUR" if "€" in s else "GBP"
    else:
        currency = next((c for c in _USD_RATE if re.search(rf"\b{c.lower()}\b", s)), None)
    if not currency:
        return None
    period = next((p for p in _PER_YEAR if p in s), "month" if currency == "BDT" else "year")
    return round(rng[1] * _PER_YEAR[period] * _USD_RATE[currency])

"""Keyless reader for pasted text. Unsure means ambiguous; app.extract.validate has the last word."""
import re

from app import extract as rules

CUR = r"(?:₹|\$|\bRs\.?|\bINR\b|\bUSD\b)"
MONEY = rf"{CUR}\s*(\d+(?:,\d+)*(?:\.\d+)?)(?:\s*(lakh|lac|crore)\b)?"
INDIA = re.compile(r"₹|\bRs\.?\s*\d|\bINR\b|\brupees?\b|\blakh\b")
OTHER_MONEY_BEFORE = re.compile(r"(?:fee|save|saving|discount|payment|EMI|cashback|minimum)[^.\n$₹]{0,15}$", re.I)
OTHER_MONEY_AFTER = re.compile(r"^\s*(?:off\b|fee\b|per month|a month|/\s*mo|monthly|cashback|discount)", re.I)


def _missing():
    return {"status": "missing", "value": None, "snippet": None}


def _pick(text, found):
    """found: [(value, match)]. One distinct unqualified value is stated, anything else ambiguous."""
    if not found:
        return _missing()
    value, match = found[0]
    window = text[max(0, match.start() - 14):match.end() + 12]
    unsure = len({v for v, _ in found}) > 1 or rules._has_range_or_bound(window)
    return {"status": "ambiguous" if unsure else "stated", "value": None if unsure else value,
            "snippet": match.group(0)}


def _all(text, pattern, value):
    return [(value(m), m) for m in re.finditer(pattern, text, re.I)]


def _amount(m):
    scale = rules.SCALES.get((m.group(2) or "").lower(), 1)
    return float(m.group(1).replace(",", "")) * scale


def _fraction(m):
    return round(float(m.group(1)) / 100, 6)


def extract(text):
    text = rules.normalize_text(text)
    market = "IN" if INDIA.search(text) else "US"
    prices = [(v, m) for v, m in _all(text, MONEY, _amount)
              if not OTHER_MONEY_BEFORE.search(text[:m.start()]) and not OTHER_MONEY_AFTER.search(text[m.end():])]
    fee = (_all(text, r"\b(?:no|zero|nil)[\s-]+(?:(?:processing|plan|set[- ]?up)[\s-]+)?fees?\b", lambda m: 0.0)
           or _all(text, rf"\bfees?\b(?:\s+of)?\s*:?\s*{MONEY}", _amount))
    interest = (_all(text, rules.CONDITIONAL_INTEREST.pattern, lambda m: "deferred")
                or _all(text, rules.WAIVED_WORDING.pattern, lambda m: "waived"))
    found = {
        "price": prices,
        "months": _all(text, r"(?<![\d.])(\d{1,3})[\s-]*months?\b", lambda m: int(m.group(1))),
        "fee": fee,
        "bank_rate": _all(text, r"(?:interest|rate)\b[^%\n]{0,40}?(\d+(?:\.\d+)?)\s*%\s*(?:p\.?a\.?|per annum|a year)", _fraction),
        "apr": _all(text, r"\bAPR\b[^%\d\n]{0,15}(\d+(?:\.\d+)?)\s*%", _fraction)
        or _all(text, r"(\d+(?:\.\d+)?)\s*%\s*APR\b", _fraction),
        "interest_type": interest,
        "monthly_payment": _all(text, rf"(?:monthly payments?|EMI)\s*(?:of\s*)?:?\s*{MONEY}", _amount)
        or _all(text, rf"{MONEY}\s*(?:per month|a month|/\s*mo\b)", _amount),
        "cash_discount": _all(text, rf"(?:\bsave|cash discount(?:\s+of)?)\s*:?\s*{MONEY}", _amount),
    }
    raw = {"market": market, "fields": {name: _pick(text, found[name]) for name in rules.FIELDS[market]}}
    return rules.validate(raw, text)

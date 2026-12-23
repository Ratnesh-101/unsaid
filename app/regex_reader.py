"""Keyless reader for pasted text. Unsure means ambiguous; app.extract.validate has the last word."""
import re

from app import extract as rules

CUR = r"(?:₹|\$|\bRs\.?|\bINR\b|\bUSD\b)"
MONEY = rf"{CUR}\s*(\d+(?:,\d+)*(?:\.\d+)?)(?:\s*(lakh|lac|crore|cr|thousand|million|k|l)s?\b)?"
INDIA = re.compile(r"₹|\bRs\.?\s*\d|\bINR\b|\brupees?\b|\blakh\b")
OTHER_MONEY_BEFORE = re.compile(r"(?:fee|save|saving|discount|payment|EMI|cashback|minimum|bonus|purchases?|over|above|credit (?:line|limit))[^.\n$₹]{0,15}$", re.I)
OTHER_MONEY_AFTER = re.compile(r"^\s*(?:off\b|fee\b|per month|a month|/\s*(?:mo|day|week)|monthly|(?:gift|voucher|coupon)\b|cashback|discount|(?:\w+\s+){0,2}(?:discount|down|deposit|fee)\b|(?:per|every|a|each)\s+(?:day|week|month)|x\s*\d|or more)", re.I)
UNSURE = re.compile(r"\b(?:between|starts?|starting|from (?:only|just)|under|as many as|minimum|or (?:higher|more)|reduced"
                    r"|penalty|late|per lakh|waive[rd]|not a|till|until|due)\b|\d\s*(?:to|-|–)\s*(?:₹|\$|Rs)", re.I)
CONDITION = re.compile(r"\b(?:if|unless|when|once|only|until|provided|must|otherwise|first|retroactive|back-?dated|accrued|paid off|on[- ]time|miss(?:ed|ing)? (?:(?:a|any|one|your) )?(?:payment|instal+ment|EMI)s?)\b", re.I)
NOT_LENDER = re.compile(r"\b(?:savings?(?: account| a/c)|FDs?|RDs?|fixed deposits?|recurring deposits?|deposits?|APY|earn\w*|returns?|invest\w*|wallet|savings rate"
                        r"|overdue|penal\w*|late|(?:home|personal|car|gold) loans?|other (?:tenures?|cards?|plans?))\b", re.I)
OTHER_APR = re.compile(r"\b(?:cash advances?|penalty|balance transfers?)\b", re.I)
OTHER_MONTHLY = re.compile(r"\b(?:subscri\w+|member\w*|insurance|warranty|protection|rent\w*)\b", re.I)
PAID_NOW = re.compile(r"\b(?:cash|in full|full payment|up-?front|outright|pay(?:ing)? (?:now|today))\b", re.I)
FEE_LIMITED = re.compile(r"^\s*(?:(?:on|for)\s+(?:orders?|purchases?|carts?|members?|(?:\w+\s+){1,2}(?:members?|cards?|customers?|users?))|before|above|over)\b", re.I)
RECUR = r"(?:per|a|an|each|every)\s+(?:month|year|week|day|quarter|annum)|/\s*(?:mo|month|yr|year)\b|monthly|yearly|annual(?:ly)?|p\.[am]\."
NOT_CASH = re.compile(rf"\b(?:exchange|cash\s?back|bonus|trade[- ]?in|cards?|coupons?|vouchers?|rewards?|points?|old|subscri\w+|member\w*|subsidy|GST|tax)\b|{RECUR}", re.I)
PERK = r"(?:warranty|guarantee|subscription|membership|servic(?:e|ing)|AMC|insurance|protection|validity)"
PERK_AFTER = re.compile(rf"^[\s-]*months?\b['’]?[\s-]*(?:of\s+)?(?:(?!(?:EMIs?|interest|financing|no|APR|with|and|plus)\b)[\w+'’-]+[\s-]+){{0,2}}(?:{PERK}\b|free\s+(?!EMI|financing|instal)\w+)|^[\s-]*months?\s+old\b", re.I)
PERK_BEFORE = re.compile(rf"\b{PERK}(?:\s+(?:of|for|is|up ?to|period))?\s*[:\-]?\s*$|\bfree\s+(?:for\s+)?(?:the\s+)?(?:first\s+)?$|\b(?:deliver\w*|returns?|ships?)\s+(?:\w+\s+)?(?:in|within)\s*$|\bvalid\s+(?:for\s+)?$", re.I)
# Wording that mentions a term the patterns below could not read: unclear, not missing.
HINTS = {
    "price": re.compile(r"[£€]\s*\d|\d\s*€|\b(?:AED|EUR|GBP)\s*\d|\d\s*(?:(?:lakh|lac|thousand|k)\s*)?rupees\b", re.I),
    "months": re.compile(r"\b(?:over|for|in)\s+\d{1,2}\s+years?\b(?!\s+(?:warranty|guarantee))|(?<![\d.,])\d{1,3}\s+(?:(?:no[- ]cost|easy|equal|monthly)\s+){0,2}(?:EMIs|instal+ments|payments)\b", re.I),
    "fee": re.compile(r"\b(?:processing|plan|set[- ]?up|financing|convenience|documentation)\s+(?:fees?|charges?)\b|\bfees?\s+(?:is\s+)?(?:waived|refunded)\b", re.I),
    "bank_rate": re.compile(r"\binterest\b[^.\n]{0,30}?\d+(?:\.\d+)?\s*%\s*(?:per month|a month|p\.?m\b)|(?<![\d.])[1-9]\d?(?:\.\d+)?\s*%\s*(?:p\.?a\.?\s*)?interest\b", re.I),
    "monthly_payment": re.compile(r"\b(?:monthly|minimum) payments?\b", re.I),
}


def _missing():
    return {"status": "missing", "value": None, "snippet": None}


def _sentence(text, match):
    return (re.split(r"[.!?]\s|\n", text[:match.start()])[-1] + match.group(0)
            + re.split(r"[.!?]\s|\n", text[match.end():])[0])


def _doubtful(name, text, match):
    if name == "bank_rate":
        return bool(NOT_LENDER.search(_sentence(text, match)))
    if name == "cash_discount":
        sentence = _sentence(text, match)
        return bool(NOT_CASH.search(sentence)) or not PAID_NOW.search(sentence)
    if name == "apr":
        return bool(OTHER_APR.search(_sentence(text, match)))
    if name == "fee" and not match.groups():
        return bool(FEE_LIMITED.search(text[match.end():]))
    if name == "monthly_payment":
        if OTHER_MONTHLY.search(_sentence(text, match)):
            return True
        before = re.split(r"[.!?,;]\s|\n", text[max(0, match.start() - 30):match.start()])[-1]
        return bool(re.search(r"\bfees?\b[\w\s:-]{0,12}$", before, re.I) or re.match(r"[\w\s]{0,10}\bfees?\b", text[match.end():], re.I))
    if name == "fee" and match.groups():
        before = re.split(r"[.!?,;]\s|\n", text[max(0, match.start() - 30):match.start()])[-1]
        after = text[match.end():match.end() + 25]
        return bool(re.search(r"\b(?:monthly|annual|yearly|membership|subscription|late|course|tuition|admission|school|college|foreclosure|pre-?closure|bounce)\b[\w\s-]{0,12}$", before, re.I)
                    or re.match(rf"\s*(?:(?:is\s+)?(?:charged|billed|payable)\s+)?(?:{RECUR})", after, re.I))
    return False


def _pick(text, found):
    """found: [(value, match)]. One distinct unqualified value is stated, anything else ambiguous."""
    if not found:
        return _missing()
    value, match = found[0]
    window = text[max(0, match.start() - 14):match.end() + 12]
    around = re.split(r"[.!?]\s|\n", text[max(0, match.start() - 25):match.start()])[-1] + match.group(0) + re.split(r"[.!?]\s|\n", text[match.end():match.end() + 25])[0]
    unsure = len({v for v, _ in found}) > 1 or rules._has_range_or_bound(window) or (not isinstance(value, str) and bool(UNSURE.search(around)))
    return {"status": "ambiguous" if unsure else "stated", "value": None if unsure else value,
            "snippet": match.group(0)}


def _all(text, pattern, value):
    return [(value(m), m) for m in re.finditer(pattern, text, re.I)]


def _amount(m):
    scale = {**rules.SCALES, "l": 1e5}.get((m.group(2) or "").lower(), 1)
    return float(m.group(1).replace(",", "")) * scale


def _fraction(m):
    return round(float(m.group(1)) / 100, 6)


def extract(text):
    text = rules.normalize_text(text)
    market = "IN" if INDIA.search(text) else "US"
    prices = [(v, m) for v, m in _all(text, MONEY, _amount)
              if not OTHER_MONEY_BEFORE.search(text[max(0, m.start() - 40):m.start()]) and not OTHER_MONEY_AFTER.search(text[m.end():])]
    fee = (_all(text, r"\b(?:no|zero|nil)[\s-]+(?:(?:processing|plan|set[- ]?up)[\s-]+)?fees?\b(?!\s+if\b)", lambda m: 0.0)
           + _all(text, r"\b(?:processing|plan|set[- ]?up)\s+fees?\s*(?:[:=-]|\bis\b)?\s*(?:nil|zero|none)\b", lambda m: 0.0)
           + _all(text, rf"\bfees?\b(?:\s+of)?\s*:?\s*{MONEY}", _amount))
    interest = (_all(text, rules.CONDITIONAL_INTEREST.pattern, lambda m: "deferred")
                or _all(text, rules.WAIVED_WORDING.pattern, lambda m: "waived"))
    found = {
        "price": prices,
        "months": _all(text, r"(?<![\d.,$₹])(\d{1,3})(?:[\s-]*months?\b(?![\s-]+(?:warranty|guarantee))|(?=\s*(?:,(?:\s*or\b)?|/|or\b)\s*(?:\d{1,3}\s*(?:,(?:\s*or\b)?|/|or\b)\s*){0,6}\d{1,3}[\s-]*months?\b))", lambda m: int(m.group(1))),
        "fee": fee,
        "bank_rate": _all(text, r"(?:interest|rate)\b[^%\n]{0,40}?(\d+(?:\.\d+)?)\s*%\s*(?:p\.?a\.?|per annum|a year)", _fraction),
        "apr": _all(text, r"\bAPR\b[^%\d\n]{0,15}(\d+(?:\.\d+)?)\s*%", _fraction)
        or _all(text, r"(?<![\d.])(\d+(?:\.\d+)?)\s*%\s*APR\b", _fraction),
        "interest_type": interest,
        "monthly_payment": _all(text, rf"(?:monthly payments?|EMIs?)\s*(?:of\s*)?:?\s*{MONEY}", _amount)
        or _all(text, rf"{MONEY}\s*(?:per month|a month|/\s*mo(?:nth)?\b)", _amount),
        "cash_discount": _all(text, rf"(?:\bsave|cash discount(?:\s+of)?)\s*:?\s*{MONEY}", _amount),
    }
    found["months"] = [(v, m) for v, m in found["months"]
                       if not (PERK_AFTER.match(text[m.end(1):]) or PERK_BEFORE.search(text[max(0, m.start() - 30):m.start()]))]
    raw = {"market": market, "fields": {name: _pick(text, found[name]) for name in rules.FIELDS[market]}}
    for name, field in raw["fields"].items():
        hint = HINTS[name].search(text) if field["status"] == "missing" and name in HINTS else None
        if hint:
            field.update(status="ambiguous", snippet=hint.group(0))
        if field["status"] == "stated" and any(_doubtful(name, text, m) for _, m in found[name]):
            field.update(status="ambiguous", value=None)
    kind = raw["fields"].get("interest_type", {})
    if kind.get("value") == "waived" and CONDITION.search(text):
        kind.update(status="ambiguous", value=None)
    return rules.validate(raw, text)

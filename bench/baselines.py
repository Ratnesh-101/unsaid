import re

from bench.fields import FIELDS

MONEY = r"(?:₹|\$|Rs\.?\s?|INR\s?|USD\s?)\s?(\d[\d,]*(?:\.\d+)?)"
PCT = r"(\d+(?:\.\d+)?)\s?%"


def _num(s):
    return float(s.replace(",", ""))


def regex_extract(text, market):
    fields = {n: {"status": "missing", "value": None, "snippet": None} for n in FIELDS[market]}

    def take(name, patterns, convert=_num):
        for p in patterns:
            m = re.search(p, text, re.I)
            if m and name in fields:
                fields[name] = {"status": "stated", "value": convert(m.group(1)) if m.groups() else convert(""),
                                "snippet": m.group(0)}
                return

    frac = lambda s: round(_num(s) / 100, 6)
    take("price", [rf"\b(?:for|price[d:]?(?:\s+at)?)\s+{MONEY}", MONEY])
    take("months", [r"(\d+)[\s-]?months?\b", r"tenure[^.\d]*(\d+)"], lambda s: int(s))
    take("fee", [r"\b(?:no|zero)\s+(?:processing\s+)?fees?\b"], lambda s: 0.0)
    if fields["fee"]["status"] == "missing":
        take("fee", [rf"\bfee\b(?:\s+of)?\s*:?\s*{MONEY}"])
    take("bank_rate", [rf"(?:interest|rate)\b[^%]{{0,40}}?{PCT}\s*(?:p\.a\.|per annum|a year)"], frac)
    take("apr", [rf"\bAPR\b[^%\d]{{0,15}}{PCT}", rf"{PCT}\s*APR"], frac)
    take("interest_type", [r"deferred interest|if not paid in full"], lambda s: "deferred")
    if fields.get("interest_type", {}).get("status") == "missing":
        take("interest_type", [r"waived"], lambda s: "waived")
    take("monthly_payment", [rf"monthly payment\s*(?:of\s*)?:?\s*{MONEY}", rf"{MONEY}\s*(?:per month|a month|/\s?mo)"])
    take("cash_discount", [rf"(?:save|cash discount(?:\s+of)?)\s*:?\s*{MONEY}", rf"{MONEY}\s+off\b"])
    return {"market": market, "fields": fields}


DIRECT_SCHEMA = {
    "type": "object",
    "properties": {
        "fields": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"}, "status": {"type": "string", "enum": ["stated", "missing", "ambiguous"]},
            "value": {"type": "string"}}, "required": ["name", "status"]}},
        "total_cost": {"type": "number"},
        "decision": {"type": "string", "enum": ["pay_now", "plan", "same", "cant_tell"]},
    },
    "required": ["fields", "total_cost", "decision"],
}


def direct_prompt(case):
    return (
        f"Market: {case['market']}. Read this financing offer.\n\n{case['ad_text']}\n\n"
        f"1. For each of these fields give status (stated, missing, ambiguous) and value if stated: "
        f"{', '.join(FIELDS[case['market']])}. Rates are fractions (16% is 0.16); interest_type is deferred or waived; "
        "other values are plain numbers.\n"
        "2. total_cost: your estimate, in the offer's currency, of everything paid above the price under the plan "
        "plus any discount given up by not paying now.\n"
        "3. decision: pay_now if paying now costs less, plan if the plan costs less, same, or cant_tell. "
        "What the buyer would otherwise do with the money is unknown."
    )


def direct_extraction(output, market):
    fields = {n: {"status": "missing", "value": None, "snippet": None} for n in FIELDS[market]}
    for f in output.get("fields", []):
        name = f.get("name")
        if name not in fields:
            continue
        value = f.get("value")
        if name != "interest_type" and value is not None:
            try:
                value = float(str(value).replace(",", ""))
            except ValueError:
                value = None
        fields[name] = {"status": f.get("status", "missing"), "value": value, "snippet": None}
    return {"market": market, "fields": fields}

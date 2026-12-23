"""Pre-publication check of offer copy: which cost terms are not stated, and what they could cost."""

from app import scenarios

ACCESSED = "2026-12-22"

TERMS = {
    "IN": ["price", "months", "fee", "bank_rate", "cash_discount"],
    "US": ["price", "months", "apr", "interest_type", "fee", "monthly_payment", "cash_discount"],
}

LABELS = {
    "price": "Price",
    "months": "Plan length",
    "fee": "Processing or plan fee",
    "bank_rate": "Lender's annual interest rate",
    "cash_discount": "Discount given up by taking the plan",
    "apr": "Annual percentage rate (APR)",
    "interest_type": "Deferred or waived interest",
    "monthly_payment": "Required monthly payment",
}

WORDING = {
    "IN": {
        "price": "Price: ₹____.",
        "months": "Repayable in ____ monthly instalments.",
        "fee": "Processing fee: ₹____ plus GST ₹____.",
        "bank_rate": "The lender charges interest at ____% a year; total interest ₹____ plus GST ₹____.",
        "cash_discount": "Price if paid in full today: ₹____. Price on EMI: ₹____.",
    },
    "US": {
        "price": "Price: $____.",
        "months": "Promotional period: ____ months.",
        "apr": "APR: ____%.",
        "interest_type": "If the balance is not paid in full within ____ months, interest "
                         "[is charged from ____ / applies only from ____] on [amount: ____].",
        "fee": "Plan fee: $____.",
        "monthly_payment": "Required monthly payment: $____. Paying $____ a month clears the balance "
                           "within the promotional period.",
        "cash_discount": "Price if paid in full today: $____. Price on the plan: $____.",
    },
}

REFERENCES_IN = [
    {
        "title": "RBI: Key Facts Statement (KFS) for Loans & Advances, RBI/2024-25/18, April 15, 2024",
        "url": "https://rbi.org.in/scripts/NotificationUser.aspx?Id=12663&Mode=0",
        "scope": "Retail and MSME term loans of the regulated entities the circular addresses, for new "
                 "loans sanctioned on or after October 1, 2024 (paras 2, 11). Credit card receivables are "
                 "exempt (para 10). It governs a pre-contract statement to borrowers, not advertising copy. "
                 "Not checked: whether later RBI Directions have replaced or consolidated it. "
                 f"Accessed {ACCESSED}.",
        "paragraph": "6, 8",
        "quote": "Para 6: APR will include all charges which are levied by the RE.\n"
                 "Para 8: Any fees, charges, etc. which are not mentioned in the KFS, cannot be charged by the "
                 "REs to the borrower at any stage during the term of the loan, without explicit consent of "
                 "the borrower.",
    },
    {
        "title": "Reserve Bank of India (Commercial Banks - Credit Cards and Debit Cards: Issuance and "
                 "Conduct) Directions, 2025",
        "url": "https://rbi.org.in/SCRIPTS/BS_ViewMasDirections.aspx?id=13155",
        "scope": "Credit cards issued by commercial banks, not by small finance, payments or local area banks. "
                 "Para 12(3) concerns converting card transactions to EMIs; it does not cover other "
                 "pay-later or term-loan offers. Accessed 2026-12-24.",
        "paragraph": "12(3)",
        "quote": "EMI conversion with interest component shall not be camouflaged as zero-interest / "
                 "no-cost EMI.",
    },
    {
        "title": "Reserve Bank of India (Non-Banking Financial Companies - Credit Cards: Issuance and "
                 "Conduct) Directions, 2025",
        "url": "https://rbi.org.in/SCRIPts/BS_ViewMasDirections.aspx?id=12956",
        "scope": "Credit cards issued by the NBFCs listed in para 3 (including HFCs), not by banks. "
                 "Para 13(3) concerns converting card transactions to EMIs; it does not cover other "
                 f"pay-later or term-loan offers. Accessed {ACCESSED}.",
        "paragraph": "13(3)",
        "quote": "EMI conversion with interest component shall not be camouflaged as zero-interest / "
                 "no-cost EMI.",
    }
]

DISCLAIMER = {
    "IN": "This is not legal advice and not a compliance determination. Whether any rule listed here "
          "applies depends on who lends and on what product; check with qualified counsel. Cost effects "
          "use assumed ranges, each listed with its source status, and are not probabilities or quotes.",
    "US": "This is not legal advice and not a compliance determination. The RBI rules do not apply to US "
          "offers, and no US legal references are given. Cost effects use assumed ranges, each listed with "
          "its source status, and are not probabilities or quotes.",
}


METHOD = {
    "IN": {
        "fee": "The fee plus 18% GST on it is added to the first instalment.",
        "bank_rate": "The lender's loan is set so the instalments repay it with interest; 18% GST on each "
                     "month's interest is added to that month's payment.",
        "cash_discount": "The discount is not one of the plan's payments: it is what paying in full today "
                         "would save against the price on the plan.",
    },
    "US": {
        "fee": "The fee is added to the first payment.",
        "cash_discount": "The discount is not one of the plan's payments: it is what paying in full today "
                         "would save against the price on the plan.",
        **dict.fromkeys(("apr", "interest_type", "monthly_payment"),
                        "Interest builds up each month on the unpaid balance. If interest is deferred and a "
                        "balance is left when the promotion ends, all of it is charged with the last payment."),
    },
}
ISOLATION = " Other cost terms are stated, assumed or set to zero as listed with each example."


def _detail(market, term, offer, result):
    examples = {}
    for side in ("low", "high"):
        flow = result["example_flows"][side]
        inputs = {k: v for k, v in flow["inputs"].items() if k not in ("alt_choice", "alt_rate")}
        examples[side] = {"inputs": {"price": offer["price"], "months": offer["months"], **inputs},
                          "outflows": flow["outflows"], "rows": flow["rows"]}
    return {
        "method": METHOD[market][term] + ISOLATION,
        "assumptions": [{"term": name, "label": LABELS[name], **entry}
                        for name, entry in result["assumptions_used"].items() if not name.startswith("alt_")],
        "examples": examples,
    }


def _none(text):
    return {"low": None, "high": None, "text": text}


def _effect(market, term, values):
    """Extra cost attributable to one term, using the other stated terms where it depends on them."""
    if term in ("price", "months"):
        return _none("Not computable: without this the plan's cost cannot be worked out.")
    if values.get("price") is None or values.get("months") is None:
        return _none("Not computable: the price or the plan length is not clearly stated.")

    if market == "IN":
        terms = {"fee": 0, "bank_rate": 0, "cash_discount": 0}
        terms[term] = None
        if term == "bank_rate":
            terms["monthly_payment"] = values.get("monthly_payment")
    else:
        if values.get("interest_type") == "waived" and term in ("apr", "monthly_payment"):
            return _none("Not computable: this model has no cost rule for this term when interest is waived.")
        terms = {"interest_type": values.get("interest_type") or "deferred", "apr": 0, "fee": 0,
                 "monthly_payment": values.get("monthly_payment"), "cash_discount": 0}
        if term in ("apr", "interest_type", "monthly_payment"):
            terms["apr"] = values.get("apr")
            terms["interest_type"] = values.get("interest_type")
        else:
            # fee and discount do not depend on the interest terms
            terms.update(interest_type="waived", monthly_payment=0)
        terms[term] = None

    offer = {"market": market, "price": values["price"], "months": values["months"], "terms": terms}
    key = "discount" if term == "cash_discount" else "charges"
    try:
        result = scenarios.evaluate(offer, known={"alt_choice": "savings"})
        assumed = result["assumptions_used"].get(term)
        low, high = result[f"{key}_min"], result[f"{key}_max"]
    except ValueError:
        return _none("Not computable: the stated terms are not valid inputs for the cost model.")

    if assumed and assumed["low"] == 0 and assumed["high"] == 0:
        return _none("Not computable: there is no assumed range for this term.")

    low, high = max(low, 0.0), max(high, 0.0)
    symbol = "₹" if market == "IN" else "$"
    what = {
        "fee": "The fee (with GST) could add" if market == "IN" else "The fee could add",
        "bank_rate": "Interest (with GST) could add",
        "cash_discount": "The discount given up could be worth",
        "apr": "Back-dated interest could add",
        "interest_type": "Depending on the interest type, back-dated interest could add",
        "monthly_payment": "Depending on the payment, back-dated interest could add",
    }[term]
    if high < 0.005:
        return _none("No back-dated interest under the stated terms, if every payment is made on time.") if term != "fee" and term != "cash_discount" else _none("No cost effect under the stated terms.")
    non_alt = [name for name in result["assumptions_used"] if not name.startswith("alt_")]
    scope = "this term only" if len(non_alt) <= 1 else "with other unstated terms"
    return {"low": low, "high": high,
            "text": f"{what} {symbol}{low:,.0f} to {symbol}{high:,.0f} (assumed range, {scope}).",
            "detail": _detail(market, term, offer, result)}


def build_report(extraction: dict, ad_text: str) -> dict:
    market = extraction.get("market")
    if market not in TERMS:
        raise ValueError("market must be 'IN' or 'US'")
    fields = extraction.get("fields") or {}

    values = {}
    for name in TERMS[market]:
        field = fields.get(name) or {}
        values[name] = field.get("value") if field.get("status") == "stated" else None

    missing = []
    for name in TERMS[market]:
        if values[name] is not None:
            continue
        status = (fields.get(name) or {}).get("status")
        missing.append({
            "term": name,
            "label": LABELS[name],
            "status": "ambiguous" if status == "ambiguous" else "missing",
            "effect": _effect(market, name, values),
            "suggested_wording": WORDING[market][name],
        })

    return {
        "market": market,
        "missing": missing,
        "references": [dict(r) for r in REFERENCES_IN] if market == "IN" else [],
        "disclaimer": DISCLAIMER[market],
    }

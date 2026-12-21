"""Seeded, clearly synthetic offers. Not real ads and not evidence of real-world accuracy."""
import random

from app import engine

SEED = 20261222
OUTSIDE = 0.12


def _draw(r, inside, outside):
    if r.random() < OUTSIDE:
        return r.uniform(*r.choice(outside)), True
    return r.uniform(*inside), False


def truth_outcome(market, price, months, t):
    """Engine applied to the hidden true values."""
    if market == "IN":
        flows = engine.india_schedule(price, months, t["fee"], t["bank_rate"])["outflows"]
    else:
        if t["interest_type"] == "deferred":
            flows = list(engine.us_deferred(price, months, t["apr"], t["monthly_payment"])["outflows"])
        else:
            flows = [price / months] * months
        flows[0] += t["fee"]
    advantage = engine.present_value(flows, t["alt_rate"]) - (price - t["cash_discount"])
    decision = "pay_now" if advantage > 0.005 else "plan" if advantage < -0.005 else "same"
    return {"total_cost": sum(flows) - price + t["cash_discount"], "decision": decision}


def _money(r, market, x):
    if market == "IN":
        return r.choice(["₹{:,.0f}", "Rs. {:.0f}", "INR {:,.0f}"]).format(x)
    return r.choice(["${:,.2f}", "${:.2f}", "USD {:.2f}"]).format(x)


def render(r, market, price, months, t, shown):
    m = lambda x: _money(r, market, x)
    pct = lambda x: f"{x * 100:.2f}%"
    head = [f"{r.choice(['Phone', 'Laptop', 'Sofa', 'Fridge', 'Television'])} for {m(price)}."]
    if market == "IN":
        head.append(r.choice([f"No-cost EMI for {months} months.", f"{months}-month no cost EMI.",
                              f"0% EMI, tenure {months} months."]))
    else:
        head.append(r.choice([f"0% interest for {months} months.", f"{months}-month 0% financing.",
                              f"No interest for {months} months."]))
    parts = []
    if "fee" in shown:
        if t["fee"] == 0:
            parts.append(r.choice(["No processing fee.", "Zero processing fee.", "No fees."]))
        else:
            v = m(t["fee"])
            parts.append(r.choice([f"Processing fee {v}.", f"A one-time processing fee of {v} applies.",
                                   f"Your bank charges {v} to set up the plan."]))
    if "bank_rate" in shown:
        v = pct(t["bank_rate"])
        parts.append(r.choice([f"Bank interest rate {v} p.a.", f"Interest is charged by the bank at {v} a year.",
                               f"Card issuer rate: {v} per annum, offset by an upfront discount."]))
    if "apr" in shown:
        v = pct(t["apr"])
        parts.append(r.choice([f"APR {v}.", f"Standard APR of {v} applies.", f"The regular rate is {v}."]))
    if "interest_type" in shown:
        if t["interest_type"] == "deferred":
            parts.append(r.choice(["Deferred interest: charged from the purchase date if not paid in full.",
                                   "Interest accrues from day one and is billed unless the balance is cleared in time."]))
        else:
            parts.append(r.choice(["Interest is waived during the promotional period.",
                                   "True 0%: no interest is added for the promotional months, even later."]))
    if "monthly_payment" in shown:
        v = m(t["monthly_payment"])
        parts.append(r.choice([f"Minimum monthly payment {v}.", f"Pay {v} per month.", f"Payments from {v}/mo."]))
    if "cash_discount" in shown:
        v = m(t["cash_discount"])
        parts.append(r.choice([f"Pay in full today and save {v}.", f"Cash discount {v}.",
                               f"{v} off if you pay upfront."]))
    r.shuffle(parts)
    return " ".join(head + parts + [r.choice(["", "T&C apply.", "Offer ends soon.", "Subject to approval."])]).strip()


def case(r, index):
    market = "IN" if index % 2 == 0 else "US"
    months = r.choice([3, 6, 9, 12] if market == "IN" else [6, 12, 18, 24])
    price = float(r.randrange(8000, 150001, 500) if market == "IN" else r.randrange(300, 4001, 50))
    out = []

    def pick(name, inside, outside, digits):
        x, is_out = _draw(r, inside, outside)
        if is_out:
            out.append(name)
        return round(x, digits)

    if market == "IN":
        t = {"fee": pick("fee", (0, 999), [(1100, 2500)], 0),
             "bank_rate": pick("bank_rate", (0.13, 0.18), [(0.09, 0.125), (0.19, 0.28)], 4),
             "cash_discount": round(price * pick("cash_discount", (0, 0.10), [(0.11, 0.18)], 4))}
        disclose = {"fee": 0.4, "bank_rate": 0.3, "cash_discount": 0.15}
    else:
        monthly = price / months
        fraction, low_payer = _draw(r, (min(0.03, 1 / months), 1 / months), [(0.01, 0.025)])
        if low_payer:
            out.append("monthly_payment")
        t = {"interest_type": "deferred" if r.random() < 0.6 else "waived",
             "apr": pick("apr", (0.20, 0.36), [(0.10, 0.19), (0.37, 0.45)], 4),
             "fee": float(pick("fee", (0, 0), [(25, 99)], 0)),
             "monthly_payment": round(min(price * fraction, monthly), 2),
             "cash_discount": float(round(price * pick("cash_discount", (0, 0.05), [(0.07, 0.12)], 4)))}
        disclose = {"interest_type": 0.6, "apr": 0.55, "fee": 0.25, "monthly_payment": 0.35, "cash_discount": 0.15}
    choice = r.choice(["savings", "borrow", "card"])
    inside, outside = {"savings": ((0.03 if market == "IN" else 0, 0.07 if market == "IN" else 0.045), [(0.08, 0.10)]),
                       "borrow": ((0.11, 0.24) if market == "IN" else (0.08, 0.36), [(0.38, 0.45)]),
                       "card": ((0.30, 0.45) if market == "IN" else (0.20, 0.30), [(0.47, 0.55)])}[choice]
    t["alt_choice"] = choice
    t["alt_rate"] = pick("alt_rate", inside, outside, 4)
    shown = {name for name, p in disclose.items() if r.random() < p}
    ad = render(r, market, price, months, t, shown)

    values = dict(t, price=price, months=months)
    fields = {}
    for name in ["price", "months", *disclose]:
        stated = name in ("price", "months") or name in shown
        fields[name] = {"status": "stated" if stated else "missing", "value": values[name] if stated else None}
    return {"id": f"syn-{index:04d}", "market": market, "ad_text": ad, "truth_fields": fields,
            "price": price, "months": months, "true": t, "outside": out,
            "truth": truth_outcome(market, price, months, t)}


def generate(n=200, seed=SEED):
    r = random.Random(seed)
    return [case(r, i) for i in range(n)]

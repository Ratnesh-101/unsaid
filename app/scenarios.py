import itertools
import math

from app import assumptions, engine

WEIGHTING = "Every combination of evenly spaced values (plus, for an unknown monthly payment, one just short of paying in full) is weighted equally. These shares are not probabilities."
ORDER = {
    "IN": ("fee", "bank_rate", "monthly_payment", "cash_discount", "alt_choice"),
    "US": ("interest_type", "apr", "fee", "monthly_payment", "cash_discount", "alt_choice"),
}
ALTS = ("savings", "borrow", "card")
INTEREST_TYPES = ("deferred", "waived")
MAX_MONEY = 1e12
MAX_RATE = 100.0
MAX_MONTHS = 600
TOLERANCE = 0.005
RATE_POINTS = 3


def _number(name, value, limit):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not 0 <= value <= limit:
        raise ValueError(f"{name} out of range")
    return float(value)


def _spread(low, high, points):
    if low == high:
        return [float(low)]
    step = (high - low) / (points - 1)
    return [low + step * i for i in range(points - 1)] + [float(high)]


def _term_value(name, value, price):
    if name == "interest_type":
        if value not in INTEREST_TYPES:
            raise ValueError("interest_type must be deferred or waived")
        return value
    value = _number(name, value, MAX_RATE if name in ("apr", "bank_rate") else MAX_MONEY)
    if name == "cash_discount" and value >= price:
        raise ValueError("cash_discount must be below the price")
    return value


def _assumed_values(name, entry, default_low, price, months, points):
    low, high = entry["low"], entry["high"]
    if entry["unit"] == "fraction_of_price":
        low = low * price
        high = None if high is None else high * price
    if name == "monthly_payment":
        edited = entry["low"] != default_low
        if not edited:
            low = min(low, 0.5 * price / months, math.inf if high is None else high)
        high = max(price / months, low) if high is None else high
    values = _spread(low, high, points)
    edge = price / months - 0.010001
    if name == "monthly_payment" and low < edge < high:
        values = sorted(values + [edge])
    return values


def _flows(market, price, months, values, fixed_payment=False):
    fee = values["fee"]
    if market == "IN":
        if fixed_payment:
            # the stated instalment already carries the interest; GST on that interest is charged on top
            monthly, balance = values["monthly_payment"], float(price)
            loan = engine.india_schedule(monthly * months, months, fee, values["bank_rate"])
            if loan["opening_balance"] <= price:
                # at this rate the instalments repay less than the price, so the rest is a discount, not a debt left over
                return loan["outflows"], loan["rows"]
            outflows, rows = [], []
            for m in range(months):
                interest = balance * values["bank_rate"] / 12
                paid = monthly + engine.GST * interest + (fee * (1 + engine.GST) if m == 0 else 0)
                after = max(balance - max(monthly - interest, 0.0), 0.0)
                outflows.append(paid)
                rows.append({"month": m + 1, "balance_start": balance, "interest_accrued": interest,
                             "payment": paid, "balance_end": after})
                balance = after
            return outflows, rows
        plan = engine.india_schedule(price, months, fee, values["bank_rate"])
        return plan["outflows"], plan["rows"]
    if values["interest_type"] == "deferred":
        plan = engine.us_deferred(price, months, values["apr"], values["monthly_payment"])
        outflows, rows = list(plan["outflows"]), plan["rows"]
    else:
        payment = price / months
        outflows = [payment] * months
        rows = [{"month": m + 1, "balance_start": price - payment * m, "interest_accrued": 0.0,
                 "payment": payment, "balance_end": price - payment * (m + 1) if m + 1 < months else 0.0}
                for m in range(months)]
    outflows[0] += fee
    return outflows, rows


def _share(rows):
    return sum(r["advantage"] > TOLERANCE for r in rows) / len(rows)


def _error(rows):
    p = _share(rows)
    return min(p, 1 - p)


def _width(rows):
    costs = [r["total_cost"] for r in rows]
    return max(costs) - min(costs)


def _verdict(advantages):
    pay_now = any(a > TOLERANCE for a in advantages)
    plan = any(a < -TOLERANCE for a in advantages)
    if pay_now and plan:
        return "cant_tell"
    return "pay_now" if pay_now else "plan" if plan else "same"


def _pick(scenarios, grid, unknowns, verdict):
    candidates = []
    for position, term in enumerate(unknowns):
        if len(grid[term]) < 2:
            continue
        groups = [[s for s in scenarios if s["inputs"][term] == v] for v in grid[term]]
        reduction = _error(scenarios) - sum(map(_error, groups)) / len(groups)
        width_reduction = _width(scenarios) - sum(map(_width, groups)) / len(groups)
        key = (round(reduction, 9), round(width_reduction, 9), -position)
        candidates.append((key, {"term": term, "reduction": reduction,
                                 "width_reduction": width_reduction, "options": list(grid[term])}))
    if not candidates:
        return None
    if verdict != "cant_tell" and all(c["width_reduction"] < 1 for _, c in candidates):
        return None
    return max(candidates, key=lambda c: c[0])[1]


def evaluate(offer, known=None, overrides=None, points=5, cases=False):
    if not isinstance(offer, dict):
        raise ValueError("offer must be an object")
    market = offer.get("market")
    entries = assumptions.merged(market, overrides)
    price = _number("price", offer.get("price"), MAX_MONEY)
    if price <= 0:
        raise ValueError("price must be above zero")
    months = offer.get("months")
    if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= MAX_MONTHS:
        raise ValueError(f"months must be a whole number from 1 to {MAX_MONTHS}")
    if isinstance(points, bool) or not isinstance(points, int) or points < 2:
        raise ValueError("points must be a whole number of at least 2")
    terms = {} if offer.get("terms") is None else offer["terms"]
    known = {} if known is None else known
    if not isinstance(terms, dict) or not isinstance(known, dict):
        raise ValueError("terms and known must be objects")
    order = ORDER[market]
    stray = set(known) - set(order) - {"alt_rate"}
    if stray:
        raise ValueError(f"unknown term: {sorted(stray)[0]}")

    given = {}
    for name in order[:-1]:
        for source in (terms, known):
            if source.get(name) is not None:
                given[name] = _term_value(name, source[name], price)

    warnings = []
    grid, unknowns, used = {}, [], []
    waived = given.get("interest_type") == "waived"
    monthly = given.get("monthly_payment")
    fixed_payment = market == "IN" and monthly is not None and monthly * months > price + months
    underpaid = waived and monthly is not None and monthly * months < price - 0.01 * months
    implied_rate = None
    if fixed_payment:
        # the yearly rate at which the stated instalments repay exactly the price, fee left out
        implied_rate = engine.nominal_apr(price, [monthly] * months)
        warnings.append(
            f"The stated instalments total more than the price, so this is not no-cost. They imply a yearly rate of "
            f"about {implied_rate:.1%}" + ("" if "bank_rate" in given else ", used here in place of the bank rate")
            + ". GST on the interest is added on top.")
        given.setdefault("bank_rate", implied_rate)
    overpaid = waived and monthly is not None and monthly * months > price + 0.01 * months
    if overpaid:
        warnings.append(
            f"Stated monthly_payment of {monthly} over {months} months totals {monthly * months:.2f}, more than the "
            f"price of {price:.2f}. The extra may be a fee or you may finish early, so the verdict is cant_tell.")
    if underpaid:
        warnings.append(
            f"Stated monthly_payment of {monthly} over {months} months totals {monthly * months:.2f}, "
            f"below the price of {price:.2f}; the payments do not clear the balance, so the verdict is cant_tell."
        )
    shortfall = price - monthly * months if market == "US" and monthly is not None and not waived else 0
    if 0.005 <= shortfall <= 0.01 * months:
        warnings.append(f"The stated payments leave {shortfall:.2f} unpaid. We assume you pay it with the last payment; "
                        "if you do not, deferred interest may be charged.")
    if market == "IN" and monthly is not None and monthly * months < price - months:
        warnings.append("The stated monthly payment does not add up to the price; it was not used.")
    for name in order[:-1]:
        if waived and name in ("apr", "monthly_payment"):
            continue
        if market == "IN" and name == "monthly_payment" and not fixed_payment:
            continue
        if name in given:
            grid[name] = [given[name]]
            continue
        unknowns.append(name)
        if name == "interest_type":
            grid[name] = list(INTEREST_TYPES)
        else:
            default_low = assumptions.merged(market)[name]["low"]
            grid[name] = _assumed_values(name, entries[name], default_low, price, months, points)
            used.append(name)

    choice, alt_rate = known.get("alt_choice"), known.get("alt_rate")
    if choice is not None and choice not in ALTS:
        raise ValueError("alt_choice must be savings, borrow or card")
    if alt_rate is not None:
        alt_rate = _number("alt_rate", alt_rate, MAX_RATE)
        choices = [choice or "custom"]
        rates = {choices[0]: [alt_rate]}
    else:
        choices = [choice] if choice is not None else list(ALTS)
        ranges = {c: (entries[f"alt_{c}"]["low"], entries[f"alt_{c}"]["high"]) for c in choices}
        count = 1 if all(low == high for low, high in ranges.values()) else RATE_POINTS
        rates = {c: _spread(low, high, count) if low != high else [float(low)] * count
                 for c, (low, high) in ranges.items()}
        used.extend(f"alt_{c}" for c in choices)
        if choice is None:
            unknowns.append("alt_choice")

    names = list(grid)
    grid["alt_choice"] = choices
    alternatives = [(c, rate) for c in choices for rate in rates[c]]
    flows_cache, apr_cache, pv_cache, scenarios = {}, {}, {}, []
    for combo in itertools.product(*(grid[n] for n in names), alternatives):
        choice_name, rate = combo[-1]
        inputs = dict(zip(names, combo), alt_choice=choice_name)
        key = tuple(inputs.get(n) for n in ("interest_type", "fee", "bank_rate", "apr", "monthly_payment"))
        if key[0] == "waived":
            key = key[:2]
        if key not in flows_cache:
            flows_cache[key] = _flows(market, price, months, inputs, fixed_payment)
        outflows, rows = flows_cache[key]
        discount = inputs["cash_discount"]
        if (key, rate) not in pv_cache:
            pv_cache[key, rate] = engine.present_value(outflows, rate)
        charges = sum(outflows) - price
        fee_cost = inputs["fee"] * (1 + engine.GST if market == "IN" else 1)
        apr = None
        if discount < price:
            if (key, discount) not in apr_cache:
                apr_cache[key, discount] = engine.nominal_apr(price, outflows, discount)
            apr = apr_cache[key, discount]
        scenarios.append({
            "inputs": inputs, "alt_rate": rate, "outflows": outflows, "rows": rows,
            "advantage": pv_cache[key, rate] - (price - discount), "charges": charges,
            "fee_cost": fee_cost, "interest_cost": charges - fee_cost, "discount": discount, "total_cost": charges + discount, "apr": apr,
            "break_even": price - pv_cache[key, rate],
        })

    def span(field):
        values = [s[field] for s in scenarios if s[field] is not None and math.isfinite(s[field])]
        return (min(values), max(values)) if values else (None, None)

    advantages = [s["advantage"] for s in scenarios]
    verdict = _verdict(advantages)
    if underpaid or overpaid:
        verdict = "cant_tell"
    result = {"verdict": verdict, "implied_rate": implied_rate, "share_pay_now": sum(a > TOLERANCE for a in advantages) / len(advantages),
              "share_plan": sum(a < -TOLERANCE for a in advantages) / len(advantages)}
    for label, field in (("advantage", "advantage"), ("charges", "charges"), ("fee_cost", "fee_cost"),
                         ("interest_cost", "interest_cost"), ("discount", "discount"),
                         ("cost", "total_cost"), ("apr", "apr"), ("break_even", "break_even")):
        result[f"{label}_min"], result[f"{label}_max"] = span(field)
    ranked = sorted(scenarios, key=lambda s: s["total_cost"])
    examples = {}
    for label, s in (("low", ranked[0]), ("mid", ranked[len(ranked) // 2]), ("high", ranked[-1])):
        examples[label] = {"outflows": list(s["outflows"]), "rows": [dict(r) for r in s["rows"]],
                           "inputs": {**s["inputs"], "alt_rate": s["alt_rate"]},
                           "total_cost": s["total_cost"], "advantage": s["advantage"]}
    result.update({"question": _pick(scenarios, grid, unknowns, verdict), "unknowns": unknowns,
                   "assumptions_used": {name: entries[name] for name in used}, "weighting": WEIGHTING,
                   "n_scenarios": len(scenarios), "example_flows": examples, "warnings": warnings})
    if cases:
        # read-only: how much paying now saves in each tested case (negative: the plan is cheaper)
        result["cases"] = [round(a, 2) if abs(a) > TOLERANCE else 0 for a in advantages]
    return result

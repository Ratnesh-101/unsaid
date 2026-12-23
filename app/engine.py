import math
from numbers import Real

GST = 0.18


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a number")
    try:
        value = float(value)
    except OverflowError:
        raise ValueError(f"{name} is too large") from None
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _nonnegative(value, name):
    value = _number(value, name)
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    return value


def _price(value):
    value = _number(value, "price")
    if value <= 0:
        raise ValueError("price must be above zero")
    return value


def _months(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("months must be a positive whole number")
    return value


def _discount(value, price):
    value = _nonnegative(value, "discount")
    if value >= price:
        raise ValueError("discount must be below the price")
    return value


def _outflows(value):
    if not isinstance(value, (list, tuple)):
        raise ValueError("outflows must be a list")
    return [_nonnegative(v, "outflow") for v in value]


def _discounted(outflows, monthly_rate):
    step = 1 / (1 + monthly_rate)
    factor, total = 1.0, 0.0
    for outflow in outflows:
        factor *= step
        if outflow:
            total += outflow * factor
    return total


def india_schedule(price, months, fee, annual_rate):
    price = _price(price)
    months = _months(months)
    fee = _nonnegative(fee, "fee")
    r = _nonnegative(annual_rate, "annual_rate") / 12

    emi = price / months
    rows = []
    for month in range(1, months + 1):
        left = months - month + 1
        # closed form each month: expm1/log1p stay accurate for very small rates, and errors do not build up at high ones
        balance = emi * left if r == 0 else emi * -math.expm1(-left * math.log1p(r)) / r
        interest = balance * r
        principal = emi - interest
        gst = GST * interest
        fee_with_gst = (1 + GST) * fee if month == 1 else 0.0
        rows.append({
            "month": month,
            "balance_start": balance,
            "interest": interest,
            "principal": principal,
            "gst": gst,
            "fee_with_gst": fee_with_gst,
            "outflow": emi + gst + fee_with_gst,
        })

    outflows = [row["outflow"] for row in rows]
    total = sum(outflows)
    return {
        "emi": emi,
        "opening_balance": rows[0]["balance_start"],
        "rows": rows,
        "outflows": outflows,
        "total_outflow": total,
        "charges": total - price,
    }


def present_value(outflows, annual_rate):
    return _discounted(_outflows(outflows), _nonnegative(annual_rate, "annual_rate") / 12)


def break_even_discount(price, outflows, alt_rate):
    return _price(price) - present_value(outflows, alt_rate)


def nominal_apr(price, outflows, discount=0):
    price = _price(price)
    target = price - _discount(discount, price)
    outflows = _outflows(outflows)
    total = sum(outflows)
    if total == 0 or total == target:
        return 0.0

    low, high = -1.0, 1.0
    while _discounted(outflows, high) > target:
        low, high = high, high * 2
    for _ in range(200):
        middle = (low + high) / 2
        if middle <= low or middle >= high:
            break
        if _discounted(outflows, middle) > target:
            low = middle
        else:
            high = middle
    return 12 * high


def cost_summary(price, outflows, discount=0, alt_rate=0):
    price = _price(price)
    discount = _discount(discount, price)
    outflows = _outflows(outflows)
    plan_pv = present_value(outflows, alt_rate)
    pay_now = price - discount
    return {
        "charges": sum(outflows) - price,
        "lost_discount": discount,
        "break_even_discount": price - plan_pv,
        "plan_pv": plan_pv,
        "pay_now": pay_now,
        "pay_now_cheaper": pay_now < plan_pv - 0.005,
        "nominal_apr": nominal_apr(price, outflows, discount),
    }


def us_deferred(price, months, apr, monthly_payment):
    price = _price(price)
    months = _months(months)
    apr = _nonnegative(apr, "apr")
    monthly_payment = _nonnegative(monthly_payment, "monthly_payment")

    balance, accrued = price, 0.0
    rows = []
    for month in range(1, months + 1):
        start = balance
        interest = balance * apr / 12
        accrued += interest
        payment = min(monthly_payment, balance)
        balance -= payment
        if balance < 0.005:
            balance = 0.0
        rows.append({
            "month": month,
            "balance_start": start,
            "interest_accrued": interest,
            "payment": payment,
            "balance_end": balance,
        })

    note = None
    back_interest = accrued if balance > 0 else 0.0
    outflows = [row["payment"] for row in rows]
    if 0 < balance <= 0.01 * months:
        # A tiny rounding shortfall left after the last payment (e.g. from a
        # rounded monthly payment) is absorbed by the final instalment instead
        # of triggering a back-interest charge.
        shortfall = balance
        outflows[-1] += shortfall
        back_interest = 0.0
        balance = 0.0
        note = (
            f"Small rounding shortfall of {shortfall:.2f} after the last payment "
            "was cleared by the final instalment; back interest waived."
        )
    else:
        outflows[-1] += balance + back_interest
    return {
        "rows": rows,
        "remaining_balance": balance,
        "accrued_interest": accrued,
        "back_interest": back_interest,
        "outflows": outflows,
        "total_paid": sum(outflows),
        "charges": back_interest,
        "note": note,
    }

import math

import pytest

from app import engine


def case(fee=199, rate=0.16):
    return engine.india_schedule(60000, 6, fee, rate)


@pytest.mark.parametrize("alt, expected", [(0.06, 322), (0.15, 1837), (0.40, 5748)])
def test_india_charges_and_break_even(alt, expected):
    plan = case()
    assert plan["charges"] == pytest.approx(721, abs=1)
    assert engine.break_even_discount(60000, plan["outflows"], alt) == pytest.approx(expected, abs=1)


def test_india_schedule_structure():
    plan = case()
    rows = plan["rows"]
    assert [r["month"] for r in rows] == [1, 2, 3, 4, 5, 6]
    assert sum(r["principal"] for r in rows) == pytest.approx(plan["opening_balance"])
    assert rows[0]["fee_with_gst"] == pytest.approx(234.82)
    assert all(r["fee_with_gst"] == 0 for r in rows[1:])
    assert plan["total_outflow"] == pytest.approx(sum(plan["outflows"]))


@pytest.mark.parametrize("discount, expected", [(0, 0.041), (3000, 0.222), (4000, 0.285)])
def test_nominal_apr(discount, expected):
    assert engine.nominal_apr(60000, case()["outflows"], discount) == pytest.approx(expected, abs=0.001)


def test_charge_range():
    charges = [case(fee, rate)["charges"]
               for fee in range(0, 1000) for rate in (0.13, 0.14, 0.15, 0.16, 0.17, 0.18)]
    assert min(charges) == pytest.approx(398, abs=1)
    assert max(charges) == pytest.approx(1724, abs=1)


@pytest.mark.parametrize("payment, remaining, back", [(100, 0, 0), (90, 120, 211.43), (60, 480, 260.91)])
def test_us_deferred(payment, remaining, back):
    plan = engine.us_deferred(1200, 12, 0.2999, payment)
    assert plan["remaining_balance"] == pytest.approx(remaining, abs=0.01)
    assert plan["back_interest"] == pytest.approx(back, abs=0.01)
    assert plan["charges"] == plan["back_interest"]
    assert plan["total_paid"] == pytest.approx(1200 + back, abs=0.01)
    assert plan["outflows"][-1] == pytest.approx(payment + remaining + back, abs=0.01)


def test_us_overpayment_and_no_payment():
    paid = engine.us_deferred(1200, 12, 0.2999, 700)
    assert paid["outflows"] == [700, 500] + [0] * 10
    assert paid["back_interest"] == 0
    unpaid = engine.us_deferred(1200, 12, 0.24, 0)
    assert unpaid["back_interest"] == pytest.approx(288)
    assert unpaid["outflows"] == [0] * 11 + [pytest.approx(1488)]


def test_one_month_and_zero_rates():
    plan = engine.india_schedule(1000, 1, 0, 0)
    assert plan["outflows"] == [1000]
    assert plan["charges"] == 0
    assert plan["opening_balance"] == 1000
    assert engine.nominal_apr(1000, plan["outflows"]) == 0
    assert engine.present_value(plan["outflows"], 0) == 1000
    one = engine.us_deferred(1000, 1, 0, 400)
    assert one["outflows"] == [1000]
    assert engine.india_schedule(1200, 12, 0, 1e-18)["opening_balance"] == pytest.approx(1200)


def test_nominal_apr_extremes():
    assert engine.nominal_apr(100, [0, 0]) == 0
    assert engine.nominal_apr(100, [50]) == pytest.approx(-6)
    assert engine.nominal_apr(100, [110], 99.999) == pytest.approx(12 * (110 / 0.001 - 1), rel=1e-6)
    assert engine.nominal_apr(100, [100 / 600] * 600) == pytest.approx(0, abs=1e-9)
    assert engine.nominal_apr(100, [0.01] * 600) < 0


def test_cost_summary_separates_charges_and_discount():
    flows = case()["outflows"]
    s = engine.cost_summary(60000, flows, 3000, 0.15)
    assert s["charges"] == pytest.approx(721, abs=1)
    assert s["lost_discount"] == 3000
    assert s["break_even_discount"] == pytest.approx(1837, abs=1)
    assert s["pay_now"] == 57000
    assert s["pay_now_cheaper"] is True
    assert s["nominal_apr"] == pytest.approx(0.222, abs=0.001)
    assert engine.cost_summary(60000, flows, 0, 0.15)["pay_now_cheaper"] is False
    assert engine.cost_summary(100, [100])["pay_now_cheaper"] is False


BAD_PRICE = [0, -1, math.nan, math.inf, "100", None, True, 10**400]
BAD_AMOUNT = [-1, math.nan, math.inf, "1", None, False]
BAD_MONTHS = [0, -1, 1.5, 6.0, "6", None, True]


@pytest.mark.parametrize("bad", BAD_PRICE)
def test_bad_price(bad):
    for call in (lambda: engine.india_schedule(bad, 6, 0, 0),
                 lambda: engine.us_deferred(bad, 6, 0, 0),
                 lambda: engine.break_even_discount(bad, [1], 0),
                 lambda: engine.nominal_apr(bad, [1]),
                 lambda: engine.cost_summary(bad, [1])):
        with pytest.raises(ValueError):
            call()


@pytest.mark.parametrize("bad", BAD_MONTHS)
def test_bad_months(bad):
    with pytest.raises(ValueError):
        engine.india_schedule(100, bad, 0, 0)
    with pytest.raises(ValueError):
        engine.us_deferred(100, bad, 0, 0)


@pytest.mark.parametrize("bad", BAD_AMOUNT)
def test_bad_amounts(bad):
    for call in (lambda: engine.india_schedule(100, 6, bad, 0),
                 lambda: engine.india_schedule(100, 6, 0, bad),
                 lambda: engine.us_deferred(100, 6, bad, 0),
                 lambda: engine.us_deferred(100, 6, 0, bad),
                 lambda: engine.present_value([bad], 0),
                 lambda: engine.present_value([1], bad),
                 lambda: engine.break_even_discount(100, [1], bad),
                 lambda: engine.nominal_apr(100, [1], bad),
                 lambda: engine.cost_summary(100, [1], 0, bad)):
        with pytest.raises(ValueError):
            call()


@pytest.mark.parametrize("discount", [100, 101])
def test_discount_at_or_above_price(discount):
    with pytest.raises(ValueError):
        engine.nominal_apr(100, [100], discount)
    with pytest.raises(ValueError):
        engine.cost_summary(100, [100], discount)


def test_us_deferred_negligible_shortfall_cleared_by_last_instalment():
    result = engine.us_deferred(1000, 12, 0.2999, 83.33)
    assert result["back_interest"] == 0
    assert result["remaining_balance"] == 0
    assert result["charges"] == 0
    assert result["total_paid"] == pytest.approx(1000, abs=0.01)
    assert result["outflows"][-1] == pytest.approx(83.33 + 0.04, abs=0.01)
    assert result["note"]


def test_us_deferred_material_shortfall_still_incurs_back_interest():
    result = engine.us_deferred(1000, 12, 0.2999, 83.00)
    assert result["back_interest"] > 0
    assert result["note"] is None


def test_us_deferred_exact_payoff_produces_no_note():
    result = engine.us_deferred(1200, 12, 0.2999, 100)
    assert result["note"] is None


@pytest.mark.parametrize("price,months,rate", [(60000, 6, 0.16), (1000, 1, 0.25), (150000, 24, 0.0975)])
def test_schedule_matches_closed_forms(price, months, rate):
    r, emi = rate / 12, price / months
    lent = emi * sum(1 / (1 + r) ** t for t in range(1, months + 1))
    s = engine.india_schedule(price, months, 0, rate)
    assert s["opening_balance"] == pytest.approx(lent, rel=1e-12)
    assert s["charges"] == pytest.approx(0.18 * (emi * months - lent), rel=1e-9)
    assert s["rows"][-1]["balance_start"] - s["rows"][-1]["principal"] == pytest.approx(0, abs=1e-6)


def test_break_even_and_apr_identities():
    outflows = engine.india_schedule(60000, 6, 199, 0.16)["outflows"]
    discount = engine.break_even_discount(60000, outflows, 0.15)
    assert 60000 - discount == pytest.approx(engine.present_value(outflows, 0.15))
    monthly = engine.nominal_apr(60000, outflows, 3000) / 12
    assert sum(o / (1 + monthly) ** t for t, o in enumerate(outflows, 1)) == pytest.approx(57000)


@pytest.mark.parametrize("rate", [4, 10, 100])
def test_high_rate_schedule_still_ends_at_zero(rate):
    rows = engine.india_schedule(60000, 120, 0, rate)["rows"]
    assert rows[-1]["balance_start"] == pytest.approx(500 / (1 + rate / 12))
    assert sum(r["principal"] for r in rows) == pytest.approx(rows[0]["balance_start"])

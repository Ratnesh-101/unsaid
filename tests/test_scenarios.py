import json
import math

import pytest

from app import assumptions, engine, scenarios

IN = {"market": "IN", "price": 60000, "months": 6, "terms": {}}
US = {"market": "US", "price": 1200, "months": 12, "terms": {}}


def offer(base, **terms):
    return {**base, "terms": terms}


def test_assumptions_file_status_matches_its_source():
    doc = assumptions.load()
    for market in doc["markets"].values():
        for entry in market.values():
            assert entry["status"] in {"sourced", "partly sourced", "unverified"}
            assert bool(entry["source_url"]) == (entry["status"] != "unverified")
            assert entry["note"] and entry["date"] == "2026-12-22"


def test_merged_marks_only_edited_entries():
    entries = assumptions.merged("IN", {"fee": {"low": 10, "high": 20}})
    assert (entries["fee"]["low"], entries["fee"]["high"]) == (10, 20)
    assert entries["fee"]["status"] == "edited by you"
    assert entries["bank_rate"]["status"] == "sourced"
    assert assumptions.merged("IN")["fee"]["high"] == 2000


@pytest.mark.parametrize("overrides", [
    {"nope": {"low": 0, "high": 1}},
    {"fee": {"low": -1, "high": 1}},
    {"fee": {"low": 0, "high": math.inf}},
    {"fee": {"low": math.nan, "high": 1}},
    {"fee": {"low": 2, "high": 1}},
    {"fee": {"low": "1", "high": 2}},
    {"fee": {"low": True, "high": 2}},
    {"fee": {"middle": 1}},
    {"fee": {"high": None}},
])
def test_bad_overrides(overrides):
    with pytest.raises(ValueError):
        assumptions.merged("IN", overrides)


@pytest.mark.parametrize("bad", [
    {"market": "UK"}, {"price": None}, {"price": 0}, {"price": "5"}, {"price": math.nan},
    {"months": None}, {"months": 0}, {"months": 1.5}, {"months": True},
    {"terms": {"fee": -1}}, {"terms": {"cash_discount": 60000}},
])
def test_invalid_offer(bad):
    with pytest.raises(ValueError):
        scenarios.evaluate({**IN, **bad})


@pytest.mark.parametrize("known", [{"alt_choice": "x"}, {"alt_rate": -0.1}, {"typo": 1}])
def test_invalid_known(known):
    with pytest.raises(ValueError):
        scenarios.evaluate(IN, known)


def test_everything_known():
    r = scenarios.evaluate(offer(IN, fee=199, bank_rate=0.16, cash_discount=0), {"alt_rate": 0.15})
    assert r["n_scenarios"] == 1
    assert r["question"] is None
    assert r["unknowns"] == []
    assert r["assumptions_used"] == {}
    assert r["charges_min"] == pytest.approx(721, abs=1)
    assert r["break_even_min"] == pytest.approx(1837, abs=1)
    assert r["advantage_min"] == pytest.approx(-r["break_even_min"])
    assert r["verdict"] == "plan"


def test_nothing_known():
    r = scenarios.evaluate(IN)
    assert r["n_scenarios"] == 5 * 5 * 5 * 9
    assert r["unknowns"] == ["fee", "bank_rate", "cash_discount", "alt_choice"]
    assert r["verdict"] == "cant_tell"
    assert 0 < r["share_pay_now"] < 1
    assert r["question"]["term"] in r["unknowns"]
    assert r["discount_max"] == pytest.approx(6000)
    bounds = [sum(engine.india_schedule(60000, 6, fee, rate)["outflows"]) - 60000
              for fee, rate in ((0, 0.0975), (2000, 0.25))]
    assert [r["charges_min"], r["charges_max"]] == pytest.approx(bounds)
    assert r["example_flows"]["low"]["total_cost"] == r["cost_min"]
    assert r["example_flows"]["high"]["total_cost"] == r["cost_max"]
    json.dumps(r, allow_nan=False)

    u = scenarios.evaluate(US)
    assert u["n_scenarios"] == 2 * 5 * 5 * 6 * 5 * 9  # monthly payment adds a point just short of full
    assert u["unknowns"] == ["interest_type", "apr", "fee", "monthly_payment", "cash_discount", "alt_choice"]
    json.dumps(u, allow_nan=False)


def test_unknown_is_not_zero():
    known = {"bank_rate": 0.16, "cash_discount": 0}
    unknown = scenarios.evaluate(offer(IN, fee=None), known)
    zero = scenarios.evaluate(offer(IN, fee=0), known)
    assert unknown["charges_max"] > zero["charges_max"]


def test_override_low_equals_high():
    r = scenarios.evaluate(IN, overrides={"fee": {"low": 199, "high": 199}})
    assert r["n_scenarios"] == 5 * 5 * 9
    assert r["assumptions_used"]["fee"]["status"] == "edited by you"


def test_known_alt_choice_covers_its_whole_range():
    base = offer(IN, fee=199, bank_rate=0.16, cash_discount=0)
    r = scenarios.evaluate(base, {"alt_choice": "card"})
    assert r["n_scenarios"] == 3
    assert r["unknowns"] == []
    ends = [scenarios.evaluate(base, {"alt_rate": rate})["break_even_min"] for rate in (0.15, 0.45)]
    assert [r["break_even_min"], r["break_even_max"]] == pytest.approx(sorted(ends))


def test_edited_rate_range_changes_the_verdict():
    base = offer(IN, fee=199, bank_rate=0.16, cash_discount=0)
    assert scenarios.evaluate(base, {"alt_choice": "card"})["verdict"] == "plan"
    wide = scenarios.evaluate(base, {"alt_choice": "card"}, {"alt_card": {"low": 0, "high": 0.75}})
    assert wide["verdict"] == "cant_tell"


def test_picker_groups_rates_by_choice():
    r = scenarios.evaluate(offer(IN, fee=199, bank_rate=0.16, cash_discount=1000))
    assert r["question"]["term"] == "alt_choice"
    assert r["question"]["options"] == ["savings", "borrow", "card"]
    assert r["question"]["reduction"] > 0


def test_point_range_keeps_choices_equally_weighted():
    r = scenarios.evaluate(offer(IN, fee=0, bank_rate=0.16, cash_discount=0),
                           overrides={"alt_card": {"low": 0.4, "high": 0.4}})
    assert r["n_scenarios"] == 9


def test_unknown_us_fee_is_not_zero():
    r = scenarios.evaluate(offer(US, interest_type="waived", cash_discount=0), {"alt_rate": 0})
    assert (r["charges_min"], r["charges_max"]) == pytest.approx((0, 150))
    assert r["assumptions_used"]["fee"]["status"] == assumptions.merged("US")["fee"]["status"]


def test_tie_at_zero_rate_still_counts_as_plan():
    r = scenarios.evaluate(offer(US, interest_type="waived", fee=0, cash_discount=0), {"alt_choice": "savings"})
    assert r["verdict"] == "plan"
    assert r["advantage_max"] == pytest.approx(0, abs=0.005)


def test_edited_payment_low_is_not_capped():
    base = offer(US, interest_type="deferred", apr=0.3, fee=0, cash_discount=0)
    default = scenarios.evaluate(base, {"alt_rate": 0})
    assert default["charges_max"] > 0
    for high in (None, 0.1):
        edited = scenarios.evaluate(base, {"alt_rate": 0}, {"monthly_payment": {"low": 0.0834, "high": high}})
        assert edited["charges_max"] == pytest.approx(0, abs=0.01)


def test_default_payment_low_stays_capped():
    base = {**US, "months": 60}
    r = scenarios.evaluate(offer(base, interest_type="deferred", apr=0.3, fee=0, cash_discount=0), {"alt_rate": 0})
    assert r["question"]["options"][0] == pytest.approx(0.5 * 1200 / 60)


def test_picker_prefers_decision_over_width():
    base = offer(IN, bank_rate=0.16, cash_discount=1000)
    narrow = {"fee": {"low": 0, "high": 999}, "alt_card": {"low": 0.3, "high": 0.45}}
    r = scenarios.evaluate(base, overrides=narrow)
    assert r["unknowns"] == ["fee", "alt_choice"]
    assert r["verdict"] == "cant_tell"
    assert r["question"]["term"] == "alt_choice"
    assert r["question"]["width_reduction"] == pytest.approx(0, abs=1e-6)

    fee_only = scenarios.evaluate(base, {"alt_choice": "card"}, narrow)
    assert fee_only["verdict"] == "plan"
    assert fee_only["cost_max"] - fee_only["cost_min"] > 1000


def test_decided_but_cost_still_open_asks():
    r = scenarios.evaluate(offer(IN, bank_rate=0.16, cash_discount=0), {"alt_rate": 0})
    assert r["verdict"] == "pay_now"
    assert r["question"]["term"] == "fee"
    assert r["question"]["reduction"] == 0


def test_waived_free_plan():
    r = scenarios.evaluate(offer(US, interest_type="waived", fee=0, cash_discount=0), {"alt_rate": 0.04})
    assert r["verdict"] == "plan"
    assert r["unknowns"] == []
    assert r["question"] is None
    assert r["charges_max"] == pytest.approx(0, abs=0.01)


def test_waived_with_zero_alt_rate_is_same():
    r = scenarios.evaluate(offer(US, interest_type="waived", fee=0, cash_discount=0), {"alt_rate": 0})
    assert r["verdict"] == "same"


def test_us_deferred_fee_and_back_interest():
    r = scenarios.evaluate(
        offer(US, interest_type="deferred", apr=0.2999, fee=10, monthly_payment=90, cash_discount=0),
        {"alt_rate": 0},
    )
    flows = r["example_flows"]["mid"]["outflows"]
    assert flows[0] == pytest.approx(100)
    assert flows[-1] == pytest.approx(90 + 120 + 211.43, abs=0.01)
    assert r["charges_min"] == pytest.approx(221.43, abs=0.01)


@pytest.mark.parametrize("months", [1, 7, 600])
def test_edge_months(months):
    json.dumps(scenarios.evaluate({**US, "months": months}, points=2), allow_nan=False)


def test_long_us_plan_can_still_charge_deferred_interest():
    offer = {"market": "US", "price": 3600.0, "months": 48,
             "terms": {"interest_type": "deferred", "apr": 0.2999, "fee": 0, "cash_discount": 0}}
    result = scenarios.evaluate(offer)
    assert result["charges_max"] > 0


def test_short_indian_instalment_is_flagged_not_silently_ignored():
    r = scenarios.evaluate(offer(IN, monthly_payment=9000))
    assert any("does not add up" in w for w in r["warnings"])


def test_payment_just_short_of_full_is_tested():
    offer_ = {"market": "US", "price": 1000, "months": 12,
              "terms": {"interest_type": "deferred", "apr": 0.27, "fee": 0, "cash_discount": 684.56}}
    assert scenarios.evaluate(offer_, {"alt_rate": 3})["verdict"] == "cant_tell"


def test_waived_overpayment_is_not_called_free():
    r = scenarios.evaluate(offer(US, interest_type="waived", fee=0, cash_discount=0, monthly_payment=110))
    assert r["verdict"] == "cant_tell" and r["warnings"]


def test_stated_instalment_above_price_keeps_gst_on_interest():
    r = scenarios.evaluate(offer(IN, monthly_payment=10001.5, bank_rate=0.15, fee=0, cash_discount=0), {"alt_rate": 0.02})
    assert r["charges_min"] > 400 and r["verdict"] == "pay_now"


@pytest.mark.parametrize("rate", [0.0975, 0.17, 0.25, 0.4])
def test_stated_instalments_above_price_repay_the_loan(rate):
    r = scenarios.evaluate(offer(IN, monthly_payment=10500, bank_rate=rate, fee=0, cash_discount=0), {"alt_rate": 0.06})
    last = r["example_flows"]["mid"]["rows"][-1]
    left = last["balance_end"] if "balance_end" in last else last["balance_start"] - last["principal"]
    assert left == pytest.approx(0, abs=0.01)
    lent = min(60000, sum(10500 / (1 + rate / 12) ** t for t in range(1, 7)))
    if lent < 60000:
        assert r["charges_min"] == pytest.approx(3000 + 0.18 * (63000 - lent))


def test_cents_left_by_rounded_payments_are_flagged():
    base = dict(interest_type="deferred", apr=0.2999, fee=0, cash_discount=0)
    r = scenarios.evaluate(offer({**US, "price": 1000}, monthly_payment=83.33, **base), {"alt_rate": 0})
    assert any("leave 0.04 unpaid" in w for w in r["warnings"])
    assert scenarios.evaluate(offer(US, monthly_payment=100, **base), {"alt_rate": 0})["warnings"] == []


@pytest.mark.parametrize("price,months,payment,rate", [
    (1000, 1, 1010, 0.12),  # one month at 1%
    (10000, 2, 5075.124378, 0.12),  # 10000 * 0.01 / (1 - 1.01**-2)
])
def test_stated_instalments_imply_the_rate(price, months, payment, rate):
    r = scenarios.evaluate({"market": "IN", "price": price, "months": months,
                            "terms": {"monthly_payment": payment, "fee": 0, "cash_discount": 0}})
    assert r["implied_rate"] == pytest.approx(rate, abs=1e-6)
    assert "bank_rate" not in r["unknowns"] and "12.0%" in r["warnings"][0]
    assert r["charges_min"] == pytest.approx(r["charges_max"])


def test_no_implied_rate_for_a_no_cost_offer():
    assert scenarios.evaluate(IN)["implied_rate"] is None


def test_cases_are_listed_only_when_asked_and_agree_with_the_shares():
    assert "cases" not in scenarios.evaluate(IN)
    r = scenarios.evaluate(IN, cases=True)
    assert len(r["cases"]) == r["n_scenarios"]
    assert sum(a > 0 for a in r["cases"]) == round(r["share_pay_now"] * r["n_scenarios"])
    assert sum(a < 0 for a in r["cases"]) == round(r["share_plan"] * r["n_scenarios"])
    assert {k: v for k, v in r.items() if k != "cases"} == scenarios.evaluate(IN)

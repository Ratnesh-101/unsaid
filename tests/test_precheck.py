import re

import pytest

from app import engine
from app.precheck import build_report


def extraction(market, **stated):
    names = {"IN": ["price", "months", "fee", "bank_rate", "cash_discount"],
             "US": ["price", "months", "apr", "interest_type", "fee", "monthly_payment", "cash_discount"]}
    fields = {n: {"status": "stated" if n in stated else "missing", "value": stated.get(n), "snippet": None}
              for n in names[market]}
    return {"market": market, "fields": fields}


def by_term(report):
    return {m["term"]: m for m in report["missing"]}


def test_india_effects_match_engine():
    terms = by_term(build_report(extraction("IN", price=60000, months=6), "No cost EMI"))
    assert set(terms) == {"fee", "bank_rate", "cash_discount"}
    assert terms["fee"]["effect"]["low"] == pytest.approx(0)
    assert terms["fee"]["effect"]["high"] == pytest.approx(1.18 * 2000)
    high_rate = engine.india_schedule(60000, 6, 0, 0.25)["charges"]
    assert terms["bank_rate"]["effect"]["high"] == pytest.approx(high_rate)
    assert terms["cash_discount"]["effect"]["high"] == pytest.approx(6000)


@pytest.mark.parametrize("market", ["IN", "US"])
def test_every_amount_has_its_range_and_flows(market):
    stated = {"price": 1200, "months": 12} | ({"interest_type": "deferred"} if market == "US" else {})
    for item in build_report(extraction(market, **stated), "")["missing"]:
        effect = item["effect"]
        detail = effect["detail"]
        assert detail["method"]
        assert item["term"] == "interest_type" or item["term"] in {a["term"] for a in detail["assumptions"]}
        assert all(a["status"] in ("unverified", "partly sourced", "sourced") and a["note"] for a in detail["assumptions"])
        for side in ("low", "high"):
            flow = detail["examples"][side]
            cost = (flow["inputs"]["cash_discount"] if item["term"] == "cash_discount"
                    else sum(flow["outflows"]) - 1200)
            assert cost == pytest.approx(effect[side], abs=0.01)


def test_assumed_amounts_have_no_paise():
    for item in build_report(extraction("IN", price=60000, months=6), "")["missing"]:
        assert not re.search(r"\.\d", item["effect"]["text"])


def test_stated_terms_are_not_listed():
    report = build_report(extraction("IN", price=60000, months=6, fee=199, bank_rate=0.16, cash_discount=0), "")
    assert report["missing"] == []


@pytest.mark.parametrize("market", ["IN", "US"])
def test_no_price_means_null_not_zero(market):
    report = build_report(extraction(market), "0% offer")
    assert report["missing"]
    for item in report["missing"]:
        assert item["effect"]["low"] is None and item["effect"]["high"] is None


def test_ambiguous_is_reported_and_not_used():
    data = extraction("IN", price=60000, months=6)
    data["fields"]["fee"] = {"status": "ambiguous", "value": 50, "snippet": "nominal fee"}
    fee = by_term(build_report(data, ""))["fee"]
    assert fee["status"] == "ambiguous"
    assert fee["effect"]["high"] == pytest.approx(1.18 * 2000)


def test_us_deferred_interest_and_assumed_fee():
    data = extraction("US", price=1200, months=12, interest_type="deferred", monthly_payment=90)
    terms = by_term(build_report(data, ""))
    top = engine.us_deferred(1200, 12, 0.36, 90)["back_interest"]
    assert terms["apr"]["effect"]["high"] == pytest.approx(top)
    assert terms["fee"]["effect"]["high"] == pytest.approx(150)


def test_us_waived_apr_is_null():
    data = extraction("US", price=1200, months=12, interest_type="waived")
    terms = by_term(build_report(data, ""))
    assert terms["apr"]["effect"]["high"] is None
    assert terms["monthly_payment"]["effect"]["high"] is None


def test_invalid_stated_value_gives_null():
    terms = by_term(build_report(extraction("IN", price=-1, months=6), ""))
    assert terms["fee"]["effect"]["low"] is None


@pytest.mark.parametrize("market", ["IN", "US"])
def test_wording_has_blanks_and_no_values(market):
    for item in build_report(extraction(market), "")["missing"]:
        assert "____" in item["suggested_wording"]
        assert not re.search(r"\d", item["suggested_wording"])


def test_references_only_for_india():
    india = build_report(extraction("IN"), "")
    assert [r["paragraph"] for r in india["references"]] == ["6, 8", "12(3)", "13(3)"]
    assert len({r["scope"] for r in india["references"]}) == len(india["references"])
    assert all("Accessed 2026-12-2" in r["scope"] for r in india["references"])
    assert "not legal advice" in india["disclaimer"]
    us = build_report(extraction("US"), "")
    assert us["references"] == []
    assert "RBI rules do not apply" in us["disclaimer"]


def test_unknown_market_rejected():
    with pytest.raises(ValueError):
        build_report({"market": "UK", "fields": {}}, "")


def test_no_zero_to_zero_back_interest_wording():
    stated = {"price": 1200, "months": 12, "monthly_payment": 100, "interest_type": "deferred"}
    report = build_report(extraction("US", **stated), "")
    assert all("$0 to $0" not in item["effect"]["text"] for item in report["missing"])

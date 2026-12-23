"""Tests for ``app.regex_reader.extract``.

Golden-sample acceptance policy: for every field in a sample's truth, the
extracted field must either match the truth exactly (same ``status`` and,
when stated, the same ``value``) or be *less certain* than the truth
(truth ``stated`` but extraction ``missing``/``ambiguous``, or truth
``missing`` with extraction ``missing``/``ambiguous``).  Reporting a
different stated value -- or stating a field the truth does not state --
is always a failure.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.regex_reader import extract  # noqa: E402

SAMPLES_DIR = ROOT / "data" / "samples"
SAMPLE_FILES = ("us-deferred.json", "in-nocost.json", "disclosed-cheap.json")
UNCERTAIN = ("missing", "ambiguous")


def _load_sample(fname):
    path = SAMPLES_DIR / fname
    assert path.is_file(), f"missing sample file: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_field_accepted(where, truth, got):
    """``got`` must equal ``truth`` (status and value) or be less certain."""
    gstatus = got.get("status")
    if gstatus == "stated":
        tstatus = truth.get("status")
        assert tstatus == "stated", (
            f"{where}: stated a value but truth status is {tstatus!r} "
            f"(false positive): got={got!r}, truth={truth!r}"
        )
        assert got.get("value") == truth.get("value"), (
            f"{where}: stated {got.get('value')!r} but truth value is "
            f"{truth.get('value')!r} (different stated value)"
        )
    else:
        assert gstatus in UNCERTAIN, (
            f"{where}: unexpected status {gstatus!r} in {got!r}"
        )


# ---------------------------------------------------------------------------
# 1. Golden samples in data/samples/
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fname", SAMPLE_FILES)
def test_golden_samples_match_truth_or_understate(fname):
    sample = _load_sample(fname)
    got = extract(sample["ad_text"])
    assert isinstance(got, dict), f"{fname}: extract() returned {got!r}"
    fields = got.get("fields")
    assert isinstance(fields, dict), f"{fname}: no 'fields' dict in {got!r}"

    for key, truth in sample["fields"].items():
        extracted = fields.get(key, {"status": "missing"})
        _assert_field_accepted(f"{fname} field {key!r}", truth, extracted)


# ---------------------------------------------------------------------------
# 2. Market detection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected_market"),
    [
        pytest.param("₹12,000 laptop, pay over 6 months.", "IN", id="rupee-symbol"),
        pytest.param("Rs. 12,000 laptop, pay over 6 months.", "IN", id="rs-dot"),
        pytest.param("INR 12,000 laptop, pay over 6 months.", "IN", id="inr"),
        pytest.param("$1,200 laptop, pay over 6 months.", "US", id="dollar"),
        pytest.param("1,200 laptop, pay over 6 months.", "US", id="no-currency"),
        pytest.param("0% APR for 3 Years.", "US", id="years-dot-must-not-trigger-in"),
    ],
)
def test_market_detection(text, expected_market):
    got = extract(text)
    market = got.get("market")
    assert market == expected_market, (
        f"text {text!r}: expected market {expected_market!r}, got {market!r}"
    )


# ---------------------------------------------------------------------------
# 3. Ranges and bounds are never stated
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("up to 24% APR", id="upper-bound-apr"),
        pytest.param("6-12 months", id="tenure-range"),
        pytest.param("from $50", id="lower-bound-amount"),
    ],
)
def test_ranges_and_bounds_never_stated(text):
    got = extract(text)
    fields = got.get("fields") or {}
    assert fields, f"extract() returned no fields for {text!r}"
    for key, field in fields.items():
        assert field.get("status") in UNCERTAIN, (
            f"{text!r}: field {key!r} must not be stated, got {field!r}"
        )


# ---------------------------------------------------------------------------
# 4. 0% promo without waived-interest wording is not a stated APR
# ---------------------------------------------------------------------------


def test_zero_percent_promo_without_waiver_not_stated():
    got = extract("$1,000. 0% APR for 12 months.")
    apr = got.get("fields", {}).get("apr", {"status": "missing"})
    assert apr.get("status") in UNCERTAIN, (
        f"0% promo APR must be ambiguous/missing without waived wording, got {apr!r}"
    )


# ---------------------------------------------------------------------------
# 5. Empty / non-offer text yields all-missing fields
# ---------------------------------------------------------------------------


def test_non_offer_text_all_fields_missing():
    got = extract("Lovely weather today.")
    fields = got.get("fields") or {}
    assert fields, "extract() returned no fields for non-offer text"
    for key, field in fields.items():
        assert field.get("status") == "missing", (
            f"non-offer text: field {key!r} must be missing, got {field!r}"
        )


@pytest.mark.parametrize("text", [
    "$1,200 sofa. Interest waived if balance cleared within 12 months. 29.99% APR",
    "$1,200 sofa, 12 months. No interest ever, if you pay off within 12 months.",
    "$1,200, 12 months. Interest is waived. Must pay the whole balance or retroactive interest applies.",
])
def test_conditional_interest_is_never_read_as_waived(text):
    assert extract(text)["fields"]["interest_type"]["value"] != "waived"


@pytest.mark.parametrize("text,name", [
    ("Phone ₹60,000. No processing fee for HDFC cards. Other cards pay a processing fee of ₹499.", "fee"),
    ("Sofa $1,200. APR is between 9.99% and 29.99%.", "apr"),
    ("Phone ₹20,000 down payment, 6 months EMI.", "price"),
    ("TV ₹60,000. 3/6/12 months EMI.", "months"),
])
def test_qualified_values_are_not_stated(text, name):
    assert extract(text)["fields"][name]["status"] != "stated"


def test_suffixes_and_speed():
    import time
    assert extract("Car kit ₹1.5 Lakhs, 12 months")["fields"]["price"]["value"] == 150000
    for text in ("0" * 10000, "₹1," * 3333, "$1 " * 3333):
        start = time.perf_counter()
        extract(text)
        assert time.perf_counter() - start < 1.5


def test_keyless_non_offer_says_no_offer_found(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(app)
    for response in (client.post("/api/extract", files={"text": (None, "Lovely weather today.")}),
                     client.post("/api/precheck", json={"text": "Lovely weather today."})):
        assert response.json()["notice"].startswith("No instalment offer found")


@pytest.mark.parametrize("text,name", [
    ("₹79,900, 6 months EMI. Savings account interest rate 7% p.a.", "bank_rate"),
    ("TV ₹45,000. Earn interest at 7.5% p.a. on our FD.", "bank_rate"),
    ("$999, 12 months. Processing fee $5 per month.", "fee"),
    ("$999, 12 months. Processing fee $5 per month.", "monthly_payment"),
    ("$600. Annual fee $39.", "fee"),
    ("Course fee ₹50,000. 10 EMIs.", "fee"),
    ("Phone ₹30,000. Save ₹3,000 exchange bonus.", "cash_discount"),
    ("Phone ₹30,000. Save ₹1,500 with HDFC card cashback.", "cash_discount"),
    ("Solar ₹2 lakh. Subsidy: save ₹78,000.", "cash_discount"),
    ("Fridge ₹25,000 with 12 months warranty.", "months"),
    ("TV $500 with 12 months free service.", "months"),
    ("TV $500 with a 12-month subscription.", "months"),
    ("Plan ₹12,000. Free for first 3 months.", "months"),
    ("Watch $399. 3, 6, or 12 months.", "months"),
])
def test_unrelated_values_are_not_stated(text, name):
    assert extract(text)["fields"][name]["status"] != "stated"


@pytest.mark.parametrize("text", [
    "TV $500, 12 months interest free.",
    "₹20,000, 12 months no cost EMI with free delivery.",
    "$900 sofa, 12 months, free installation.",
])
def test_plan_length_still_stated(text):
    assert extract(text)["fields"]["months"]["value"] == 12


@pytest.mark.parametrize("text,name", [
    ("TV $700. 6 months. No fees on orders over $1,000.", "fee"),
    ("TV $900, 12 months. No plan fee for Gold members.", "fee"),
    ("Dresser $600, 6 months. Save $50 on delivery.", "cash_discount"),
    ("Dishwasher $750 (save $150). 12 months special financing.", "cash_discount"),
    ("Phone \u20b930,000, 6 months EMI. Home loans at interest rate 8.5% p.a.", "bank_rate"),
    ("TV \u20b930,000, 6 months EMI. Overdue interest charged at 36% p.a.", "bank_rate"),
    ("Couch $1,500, 24 months. Cash advance APR 31.49%.", "apr"),
    ("$1,500 couch, 12 months. Interest is waived. Miss a payment and the full interest is added.", "interest_type"),
    ("6 months no-cost EMI on carts above \u20b910,000.", "price"),
    ("6 months no-cost EMI. Free \u20b95,000 gift card.", "price"),
    ("Credit line of $5,000. 0% for 12 months.", "price"),
    ("Just \u20b999 a day! 12 months EMI.", "price"),
    ("Kitchen $8,000. Delivery in 2 months.", "months"),
    ("Refurbished phone, 8 months old, \u20b918,000.", "months"),
    ("Offer valid 3 months. AC \u20b940,000.", "months"),
    ("Subscription is $20/month. Freezer $500, 10 months.", "monthly_payment"),
])
def test_other_amounts_and_conditions_are_not_stated(text, name):
    assert extract(text)["fields"][name]["status"] != "stated"


@pytest.mark.parametrize("text,name", [
    ("Laptop \u20b960,000, 9 months. Processing fee 2% of the loan amount.", "fee"),
    ("Sofa \u20b945,000, 6 months. \u20b9299 processing fee applies.", "fee"),
    ("Phone \u20b940,000, 12 months EMI, interest 1.33% per month.", "bank_rate"),
    ("Sofa $3,600, pay over 3 years.", "months"),
    ("TV \u20b928,990 in 9 no-cost EMIs.", "months"),
    ("Recliner $1,099. Minimum payments required.", "monthly_payment"),
    ("Sofa \u00a3999, 24 months.", "price"),
])
def test_mentioned_but_unread_terms_are_unclear_not_missing(text, name):
    assert extract(text)["fields"][name]["status"] == "ambiguous"


@pytest.mark.parametrize("text,name,value", [
    ("Fridge Rs. 32,490/-, 6 months. Processing fee: Nil.", "fee", 0),
    ("Own it at \u20b92,499/month for 12 months.", "monthly_payment", 2499),
    ("Course \u20b954,000 on 6 EMIs of \u20b99,000.", "monthly_payment", 9000),
    ("Pay in full today and save $80. Grill $1,000, 10 months.", "cash_discount", 80),
])
def test_plain_wording_is_stated(text, name, value):
    assert extract(text)["fields"][name]["value"] == value

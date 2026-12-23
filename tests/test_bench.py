import json

import pytest

from bench import baselines, checks, realset, run, synthetic


def test_offer_files_have_expected_slot_counts():
    for split, n in (("dev", 25), ("heldout", 15)):
        offers = realset.load(split, allow_heldout=True)
        assert len(offers) == n


def test_heldout_locked_without_flag():
    with pytest.raises(realset.HeldOutLocked):
        realset.load("heldout")


def test_default_run_never_reads_heldout(tmp_path, monkeypatch):
    seen = []
    real = realset.load
    monkeypatch.setattr(realset, "load", lambda split, allow_heldout=False: seen.append(split) or real(split, allow_heldout))
    monkeypatch.setattr(run, "SAVED", tmp_path / "saved")
    run.main(["--n", "4", "--out", str(tmp_path)])
    assert seen == ["dev"]
    text = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "NOT real-world accuracy" in text
    assert "Model asked directly: NOT RUN" in text
    assert "Our model extractor: NOT RUN" in text


def test_no_model_call_without_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "SAVED", tmp_path)
    monkeypatch.setattr(run.vision, "complete_json", lambda *a, **k: pytest.fail("model called"))
    case = synthetic.generate(1)[0]
    assert run.direct_output(case, False) == (None, None)
    assert run.our_extraction(case, False) == (None, None)


def test_synthetic_is_seeded_and_stresses_ranges():
    a = synthetic.generate(200)
    assert a == synthetic.generate(200)
    assert a != synthetic.generate(200, seed=1)
    assert 0 < sum(bool(c["outside"]) for c in a) < 200
    assert {c["truth"]["decision"] for c in a} >= {"pay_now", "plan"}


def test_truth_uses_engine_on_true_values():
    t = {"fee": 199, "bank_rate": 0.16, "cash_discount": 0, "alt_rate": 0.06}
    out = synthetic.truth_outcome("IN", 60000, 6, t)
    assert out["total_cost"] == pytest.approx(721, abs=1)
    assert out["decision"] == "plan"


def test_regex_parser_and_scoring():
    text = "Phone for ₹60,000. No-cost EMI for 6 months. Processing fee ₹199."
    got = baselines.regex_extract(text, "IN")
    case = {"truth_fields": {"price": {"status": "stated", "value": 60000}, "months": {"status": "stated", "value": 6},
                             "fee": {"status": "stated", "value": 199}, "bank_rate": {"status": "missing", "value": None},
                             "cash_discount": {"status": "missing", "value": None}}}
    assert run.score_fields(case, got) == (3, 0, 0, 2, 2)
    assert run.score_fields(case, None) == (0, 0, 3, 0, 2)


def test_partly_filled_offer_is_rejected(tmp_path, monkeypatch):
    offer = realset.load("dev")[0]
    offer["url"] = "x"
    (tmp_path / "dev.json").write_text(json.dumps({"offers": [offer]}), encoding="utf-8")
    monkeypatch.setattr(realset, "DIR", tmp_path)
    ready, total, bad = realset.cases("dev")
    assert not ready and total == 1 and bad


def test_saved_raw_reply_goes_through_current_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "SAVED", tmp_path)
    missing = {"status": "missing", "value": None, "snippet": None}
    reply = {"market": "IN", "fields": {"fee": {"status": "stated", "value": 5, "snippet": "not in the ad"}}}
    reply["fields"].update({n: missing for n in ("price", "months", "bank_rate", "cash_discount")})
    monkeypatch.setattr(run.vision, "complete_json", lambda *a, **k: reply)
    case = synthetic.generate(1)[0]
    run.our_extraction(case, True)
    monkeypatch.setattr(run.vision, "complete_json", lambda *a, **k: pytest.fail("model called"))
    got, error = run.our_extraction(case, False)
    assert error is None and got["fields"]["fee"]["status"] == "ambiguous"


def test_outside_terms_flags_only_out_of_range_terms():
    inside = {"fee": 20.0, "monthly_payment": 30.0, "alt_choice": "savings", "alt_rate": 0.02}
    assert list(synthetic._outside_terms("US", 1000, 24, inside)) == []

    outside = {"fee": 199.0, "monthly_payment": 50.0, "alt_choice": "savings", "alt_rate": 0.10}
    assert sorted(synthetic._outside_terms("US", 1000, 24, outside)) == [
        "alt_rate",
        "fee",
        "monthly_payment",
    ]

    mixed = {"fee": 20.0, "monthly_payment": 60.0, "alt_choice": "savings", "alt_rate": 0.02}
    assert list(synthetic._outside_terms("US", 1000, 24, mixed)) == ["monthly_payment"]
    assert list(synthetic._outside_terms("US", 1000, 12, mixed)) == []


def test_truth_outcome_tie_threshold():
    tie = {"fee": 0, "bank_rate": 0.0, "cash_discount": 0.0, "alt_rate": 0.0}
    assert synthetic.truth_outcome("IN", 60000, 6, tie)["decision"] == "same"

    near_tie = {"fee": 0.004, "bank_rate": 0.0, "cash_discount": 0.0, "alt_rate": 0.0}
    assert synthetic.truth_outcome("IN", 100, 2, near_tie)["decision"] == "same"

    plan = {"fee": 199, "bank_rate": 0.16, "cash_discount": 0.0, "alt_rate": 0.06}
    assert synthetic.truth_outcome("IN", 60000, 6, plan)["decision"] == "plan"

    costly_plan = {"fee": 0, "bank_rate": 0.60, "cash_discount": 0.0, "alt_rate": 0.0}
    assert synthetic.truth_outcome("IN", 60000, 6, costly_plan)["decision"] == "pay_now"


def test_forced_verdict_rules():
    assert run.forced_verdict({"verdict": "pay_now", "share_pay_now": 0.1}) == "pay_now"
    assert run.forced_verdict({"verdict": "plan", "share_pay_now": 0.9}) == "plan"
    assert run.forced_verdict({"verdict": "same", "share_pay_now": 0.4}) == "same"
    assert run.forced_verdict({"verdict": "cant_tell", "share_pay_now": 0.75}) == "pay_now"
    assert run.forced_verdict({"verdict": "cant_tell", "share_pay_now": 0.25}) == "plan"
    assert run.forced_verdict({"verdict": "cant_tell", "share_pay_now": 0.5}) == "same"


def _row(verdict, share, questions, final, correct):
    at = {
        "cost": 5.0,
        "verdict": verdict,
        "forced_verdict": final,
        "covered": bool(correct),
        "width": share,
    }
    return {"at0": dict(at), "at1": dict(at), "questions": questions, "final": final}


def test_aggregate_splits_final_and_decided_accuracy():
    cases = [
        {"id": "c1", "price": 100, "truth": {"total_cost": 5, "decision": "pay_now"}},
        {"id": "c2", "price": 100, "truth": {"total_cost": 5, "decision": "plan"}},
        {"id": "c3", "price": 100, "truth": {"total_cost": 5, "decision": "plan"}},
    ]
    rows = {
        "ours": {
            "c1": _row("pay_now", 0.9, 2, "pay_now", True),
            "c2": _row("cant_tell", 0.5, None, "cant_tell", False),
            "c3": _row("plan", 0.1, 6, "plan", True),
        }
    }
    agg = run.aggregate(cases, rows)["ours"]
    assert agg["decided"] == pytest.approx(2 / 3)
    assert agg["mean_q"] == pytest.approx(4.0)
    assert agg["final_accuracy"] == pytest.approx(2 / 3)
    assert agg["decided_accuracy"] == pytest.approx(1.0)


def test_aggregate_zero_decided_case():
    cases = [
        {"id": "c1", "price": 100, "truth": {"total_cost": 5, "decision": "pay_now"}},
        {"id": "c2", "price": 100, "truth": {"total_cost": 5, "decision": "plan"}},
    ]
    rows = {
        "ours": {
            "c1": _row("cant_tell", 0.5, None, "cant_tell", False),
            "c2": _row("cant_tell", 0.5, None, "cant_tell", False),
        }
    }
    agg = run.aggregate(cases, rows)["ours"]
    assert agg["decided"] == 0.0
    assert agg["mean_q"] is None
    assert agg["decided_accuracy"] is None
    assert agg["final_accuracy"] == 0.0


def test_aggregate_losses_skip_none_decided_metrics():
    cases = [
        {"id": "c1", "price": 100, "truth": {"total_cost": 5, "decision": "pay_now"}},
        {"id": "c2", "price": 100, "truth": {"total_cost": 5, "decision": "plan"}},
    ]
    rows = {
        "ours": {
            "c1": _row("cant_tell", 0.5, None, "cant_tell", False),
            "c2": _row("cant_tell", 0.5, None, "cant_tell", False),
        },
        "regex": {
            "c1": _row("pay_now", 1.0, 1, "pay_now", True),
            "c2": _row("plan", 0.0, 3, "plan", True),
        },
    }
    agg = run.aggregate(cases, rows)
    assert agg["ours"]["mean_q"] is None
    assert agg["ours"]["decided_accuracy"] is None
    assert agg["regex"]["mean_q"] == pytest.approx(2.0)
    fields = {
        "ours": {"f1": 1.0, "recall": 1.0, "per_case": {}},
        "regex": {"f1": 1.0, "recall": 1.0, "per_case": {}},
    }
    run.aggregate_losses(agg, fields)


def test_main_reports_all_accuracy_sections(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "SAVED", tmp_path / "saved")
    run.main(["--n", "4", "--out", str(tmp_path)])
    text = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "forced-choice accuracy" in text
    assert "accuracy (all)" in text
    assert "accuracy when decided" in text


def _filled_offer(**changes):
    offer = {"id": "dev-01", "market": "IN", "url": "u", "source_title": "s", "offer_date": "2026-12-01",
             "collected_on": "2026-12-24", "checked_by": "a", "checked_on": "2026-12-24",
             "ad_text": "Phone for ₹60,000.\nBank rate 16% p.a.",
             "fields": {n: {"status": "missing", "value": None, "snippet": None} for n in run.FIELDS["IN"]}}
    offer["fields"]["price"] = {"status": "stated", "value": 60000, "snippet": "₹60,000"}
    offer["fields"].update(changes)
    return offer


@pytest.mark.parametrize("field, value, snippet, message", [
    ("bank_rate", 16, "16% p.a.", "fraction"),
    ("price", "60000", "₹60,000", "number"),
    ("price", 60000, "₹60,000 only", "not in ad_text"),
])
def test_wrongly_typed_offer_values_are_rejected(field, value, snippet, message):
    assert realset.problems(_filled_offer(bank_rate={"status": "stated", "value": 0.16, "snippet": "16%  p.a."})) == []
    out = realset.problems(_filled_offer(**{field: {"status": "stated", "value": value, "snippet": snippet}}))
    assert len(out) == 1 and message in out[0]


def test_missing_offer_value_must_be_empty():
    assert realset.problems(_filled_offer(fee={"status": "missing", "value": 0, "snippet": None}))


def _closed_form(case):
    """Cost and decision from closed forms, written without app.engine."""
    p, n, t = case["price"], case["months"], case["true"]
    alt = t["alt_rate"] / 12
    if case["market"] == "IN":
        r = t["bank_rate"] / 12
        left = [p / n * (1 - (1 + r) ** -(n - k)) / r for k in range(n)]
        flows = [p / n + 0.18 * r * b for b in left]
        flows[0] += 1.18 * t["fee"]
        cost = 0.18 * (p - left[0]) + 1.18 * t["fee"]
    else:
        m, cost, flows = t["monthly_payment"], t["fee"], [p / n] * n
        if t["interest_type"] == "deferred":
            interest = t["apr"] / 12 * (n * p - m * n * (n - 1) / 2) if m * n < p - 0.01 * n else 0
            cost += interest
            flows = [m] * n
            flows[-1] += p - m * n + interest
        flows[0] += t["fee"]
    advantage = sum(f / (1 + alt) ** (k + 1) for k, f in enumerate(flows)) - (p - t["cash_discount"])
    return cost + t["cash_discount"], "pay_now" if advantage > 0.005 else "plan" if advantage < -0.005 else "same"


@pytest.mark.parametrize("seed", [synthetic.SEED, 20261301])
def test_ground_truth_matches_an_independent_calculation(seed):
    for case in synthetic.generate(200, seed):
        cost, decision = _closed_form(case)
        assert case["truth"]["total_cost"] == pytest.approx(cost, abs=1e-6), case["id"]
        assert case["truth"]["decision"] == decision, case["id"]


def test_point_policy_with_answers_drops_a_payment_unused_under_waived_interest():
    case = {"id": "x", "market": "US", "price": 1000.0, "months": 10}
    terms = {"apr": None, "interest_type": None, "fee": None, "monthly_payment": 50.0, "cash_discount": None}
    ev = run.Evaluator()
    assert run.point_policy(case, terms, "zero", ev)["verdict"] == "cant_tell"
    assert run.point_policy(case, terms, "zero", ev, {})["verdict"] == "plan"
    assert run.point_policy(case, terms, "zero", ev, {"cash_discount": 900.0})["verdict"] == "pay_now"


def test_checks_sign_test_and_table():
    assert checks.sign_test(0, 0) == 1.0
    assert checks.sign_test(3, 0) == pytest.approx(0.25)
    cases = synthetic.generate(4)
    text = "\n".join(checks.compare(cases, {c["id"]: baselines.regex_extract(c["ad_text"], c["market"]) for c in cases}))
    assert "always answer pay_now" in text and "of 4" in text


@pytest.mark.parametrize("name, start, end", [
    ("docs/benchmark.md", "#### 200 synthetic cases (regex", "## Two-question lookahead"),
    ("README.md", "## Evaluation", "## Limitations"),
    ("DEVPOST.md", "## Results against baselines", "## Limitations and risks"),
])
def test_published_benchmark_rows_match_the_results_files(name, start, end):
    results = "".join(p.read_text(encoding="utf-8") for p in sorted((run.ROOT / "results").rglob("*.md")))
    text = (run.ROOT.parent / name).read_text(encoding="utf-8")
    rows = [line.replace("ours (model)", "ours") for line in text[text.index(start):text.index(end)].splitlines()
            if line.startswith("| ") and any(ch.isdigit() for ch in line.replace("F1", ""))]
    assert rows and [r for r in rows if r not in results] == []

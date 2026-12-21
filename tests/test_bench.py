import json

import pytest

from bench import baselines, realset, run, synthetic


def test_templates_are_empty_with_expected_sizes():
    for split, n in (("dev", 25), ("heldout", 15)):
        offers = realset.load(split, allow_heldout=True)
        assert len(offers) == n
        assert all(realset.is_empty(o) for o in offers)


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

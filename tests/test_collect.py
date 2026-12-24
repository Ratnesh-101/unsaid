import json
import shutil

import pytest

from bench import collect, realset

AD = "FAKE TEST OFFER. Widget $300.\nPay over 3 months.\nProcessing fee $5."
ANSWERS = ["http://example.invalid/fake", "Fake seller", "2026-01-01", "Tester One", *AD.split("\n"), ".",
           "s", "300", "$300", "s", "3", "3 months", "m", "m", "s", "5", "Processing fee $5", "m", "m"]


def test_a_fake_offer_goes_end_to_end_and_real_files_are_unchanged(tmp_path, monkeypatch):
    real = (realset.DIR / "dev.json").read_bytes()
    shutil.copy(realset.DIR / "dev.json", tmp_path / "dev.json")
    monkeypatch.setattr(realset, "DIR", tmp_path)
    slot = next(o["id"] for o in realset.load("dev") if o["market"] == "US" and realset.is_empty(o))
    said, answers = [], iter(ANSWERS)
    assert collect.fill(slot, ask=lambda _: next(answers), say=said.append)
    assert realset.cases("dev")[0] == []
    same = iter(["tester one", "y"])
    assert not collect.confirm(slot, ask=lambda _: next(same), say=said.append)
    other = iter(["Tester Two", "y"])
    assert collect.confirm(slot, ask=lambda _: next(other), say=said.append)
    assert [c["id"] for c in realset.cases("dev")[0]] == [slot]
    said.clear()
    collect.score(say=said.append)
    report = "\n".join(said)
    assert "1 of 25" in report and "very small" in report and "model | not run" in report
    assert "no-key reader" in report and "benchmark regex parser" in report
    monkeypatch.undo()
    assert (realset.DIR / "dev.json").read_bytes() == real


def staged(tmp_path, monkeypatch):
    shutil.copy(realset.DIR / "dev.json", tmp_path / "dev.json")
    monkeypatch.setattr(realset, "DIR", tmp_path)
    return next(o["id"] for o in realset.load("dev") if o["market"] == "US" and realset.is_empty(o))


def run_fill(slot, answers, said=None):
    feed = iter(answers)
    return collect.fill(slot, ask=lambda _: next(feed), say=(said if said is not None else []).append)


def saved(slot):
    return next(o for o in realset.load("dev") if o["id"] == slot)


def test_only_the_failing_answer_is_asked_again(tmp_path, monkeypatch):
    slot = staged(tmp_path, monkeypatch)
    answers = [*ANSWERS]
    at = answers.index("s")
    answers[at + 1:at + 3] = ["nan", "inf", "-1", "16%", "$300", "n", "$300", "y", "$999", "", "$300"]
    said = []
    assert run_fill(slot, answers, said)
    offer = saved(slot)
    assert offer["ad_text"] == AD and offer["fields"]["price"] == {"status": "stated", "value": 300, "snippet": "$300"}
    assert sum(line.startswith("  Not accepted") for line in said) == 4
    assert sum("words that are in the ad" in line for line in said) == 2


@pytest.mark.parametrize("raw, name, market, value", [
    ("₹1,000", "price", "IN", 1000), ("₹1,00,000", "price", "IN", 100000), ("$300", "fee", "US", 300),
    ("16%", "bank_rate", "IN", 0.16), ("29.99%", "apr", "US", 0.2999), ("0.16", "apr", "US", 0.16)])
def test_typed_amounts_are_read(raw, name, market, value):
    assert collect.number(raw, name, market) == (value, None)


@pytest.mark.parametrize("raw, name, market", [
    ("nan", "price", "US"), ("inf", "price", "US"), ("1e999", "fee", "US"), ("-5", "fee", "US"),
    ("16%", "fee", "US"), ("16", "apr", "US"), ("₹300", "price", "US"), ("$300", "price", "IN"),
    ("1,5", "price", "US"), ("2.5", "months", "US"), ("0", "months", "US"), ("three", "price", "US")])
def test_bad_numbers_are_refused_not_crashed_on(raw, name, market):
    value, problem = collect.number(raw, name, market)
    assert value is None and problem


def test_an_interrupted_fill_resumes_and_never_counts(tmp_path, monkeypatch):
    slot = staged(tmp_path, monkeypatch)
    before = (tmp_path / "dev.json").read_bytes()
    stop = ANSWERS.index("s") + 3
    with pytest.raises(StopIteration):
        run_fill(slot, ANSWERS[:stop])
    assert collect.draft_path(slot).exists()
    assert (tmp_path / "dev.json").read_bytes() == before
    assert realset.cases("dev")[0] == [] and realset.cases("dev")[2] == {}
    assert run_fill(slot, ["", *ANSWERS[stop:]])
    assert saved(slot)["ad_text"] == AD and saved(slot)["fields"]["price"]["value"] == 300
    assert not collect.draft_path(slot).exists()


def test_the_ad_can_be_pasted_again_without_losing_the_rest(tmp_path, monkeypatch):
    slot = staged(tmp_path, monkeypatch)
    typo = [a.replace("Widget $300.", "Widget $30O.") for a in ANSWERS]
    at = typo.index("s")
    answers = [*typo[:at + 2], "!ad", *AD.split("\n"), ".", *ANSWERS[at:]]
    assert run_fill(slot, answers)
    assert saved(slot)["ad_text"] == AD


def test_drafts_are_ignored_by_git():
    assert "bench/offers/drafts/" in (realset.DIR.parents[1] / ".gitignore").read_text(encoding="utf-8")


def test_saving_keeps_the_file_format(tmp_path, monkeypatch):
    original = json.loads((realset.DIR / "dev.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(realset, "DIR", tmp_path)
    collect.save(original["offers"])
    assert json.loads((tmp_path / "dev.json").read_text(encoding="utf-8")) == original

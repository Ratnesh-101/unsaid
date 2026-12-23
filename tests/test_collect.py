import json
import shutil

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


def test_a_snippet_that_is_not_in_the_ad_is_not_saved(tmp_path, monkeypatch):
    shutil.copy(realset.DIR / "dev.json", tmp_path / "dev.json")
    monkeypatch.setattr(realset, "DIR", tmp_path)
    before = (tmp_path / "dev.json").read_bytes()
    slot = next(o["id"] for o in realset.load("dev") if o["market"] == "US")
    bad = [x if x != "$300" else "$999" for x in ANSWERS]
    answers = iter(bad)
    assert not collect.fill(slot, ask=lambda _: next(answers), say=lambda _: None)
    assert (tmp_path / "dev.json").read_bytes() == before


def test_saving_keeps_the_file_format(tmp_path, monkeypatch):
    original = json.loads((realset.DIR / "dev.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(realset, "DIR", tmp_path)
    collect.save(original["offers"])
    assert json.loads((tmp_path / "dev.json").read_text(encoding="utf-8")) == original

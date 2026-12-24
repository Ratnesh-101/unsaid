from bench import hard


def test_truth_is_reproducible_and_splits_share_no_wording():
    assert hard.generate("report", 20) == hard.generate("report", 20)
    bank = hard.templates()
    for category, splits in bank.items():
        if category != "note":
            assert not set(splits["dev"]) & set(splits["report"]), category


def test_every_stated_truth_is_written_in_its_ad():
    for case in hard.generate("report", 100):
        price = case["truth_fields"]["price"]["value"]
        assert hard.money(case["market"], price) in case["ad_text"]


def test_lakh_grouping():
    assert hard.money("IN", 124999) == "₹1,24,999"
    assert hard.money("IN", 500) == "₹500"


def test_report_only_words_really_are_absent_from_the_dev_wordings():
    import re
    bank = hard.templates()
    text = {s: " ".join(x for k, v in bank.items() if k != "note" for x in v[s]) for s in ("dev", "report")}
    for words in hard.REPORT_ONLY.values():
        for word in words:
            assert not re.search(word, text["dev"], re.I) and re.search(word, text["report"], re.I), word


def test_removing_them_is_temporary():
    from app import extract
    before = dict(extract.NOT_ABOUT)
    with hard.without_report_words():
        assert extract.NOT_ABOUT != before and "restocking" not in extract.NOT_ABOUT["fee"]
        assert "may" in extract.NOT_ABOUT["fee"]
    assert extract.NOT_ABOUT == before

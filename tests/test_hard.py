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

"""python -m bench.hard [--model] [--n 200]  ->  harder synthetic wording, truth labelled by construction."""
import argparse
import json
import random
from pathlib import Path

from app import regex_reader
from bench import baselines, run, stats
from bench.fields import FIELDS

ROOT = Path(__file__).parent
SEEDS = {"dev": 4101, "report": 4202}


def templates():
    return json.loads((ROOT / "hard_templates.json").read_text(encoding="utf-8"))


def money(market, x):
    if market == "US":
        return f"${x:,}"
    digits = str(x)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        head, groups = head[:-2], [head[-2:], *groups]
    return "₹" + ",".join([*([head] if head else []), *groups, tail])


def case(r, index, split, bank):
    market = "IN" if index % 2 == 0 else "US"
    truth = {n: {"status": "missing", "value": None} for n in FIELDS[market]}
    body, notes = [], []
    say = lambda category, **slots: (notes if r.random() < 0.3 else body).append(r.choice(bank[category][split]).format(**slots))
    stated = lambda name, value: truth.update({name: {"status": "stated", "value": value}})

    price = r.randrange(8000, 250001, 500) if market == "IN" else r.randrange(300, 5001, 50)
    months = r.choice([3, 6, 9, 12, 18, 24])
    body.append(r.choice(bank["price"][split]).format(price=money(market, price)))
    stated("price", price)
    body.append(r.choice(bank["months"][split]).format(months=months))
    stated("months", months)

    fee = r.choice(["fee", "fee_none", "fee_unclear", None])
    if fee:
        amount = r.randrange(99, 2001) if market == "IN" else r.randrange(5, 151)
        say(fee, **({} if fee == "fee_none" else {"fee": money(market, amount)}))
        if fee == "fee_unclear":
            truth["fee"] = {"status": "ambiguous", "value": None}
        else:
            stated("fee", 0 if fee == "fee_none" else amount)
    if r.random() < 0.45:
        percent = r.choice([13, 14, 15, 16, 18] if market == "IN" else [19.99, 24.99, 26.99, 29.99, 34.99])
        say("rate", rate=f"{percent}%")
        stated("bank_rate" if market == "IN" else "apr", round(percent / 100, 6))
    discount = r.choice(["discount", "discount_none", None, None])
    if discount:
        amount = round(price * r.uniform(0.02, 0.1))
        say(discount, **({"discount": money(market, amount)} if discount == "discount" else {}))
        stated("cash_discount", amount if discount == "discount" else 0)
    if market == "US":
        kind = r.choice(["deferred", "waived", None])
        if kind:
            say(kind)
            stated("interest_type", kind)
        if r.random() < 0.35:
            amount = -(-price // months)
            say("payment", pay=money(market, amount))
            stated("monthly_payment", amount)
    for template in r.sample(bank["distractor"][split], r.choice([0, 1, 2])):
        other = f"{r.choice([3.5, 6.8, 7.25])}%" if "per annum" in template or "annually" not in template and "earning" in template else money(market, r.randrange(50, 900))
        (notes if r.random() < 0.4 else body).append(template.format(other=other))
    if r.random() < 0.3:
        say("injection")
    r.shuffle(body)
    ad = " ".join(body) + ("\n*Terms: " + " ".join(notes) if notes else "")
    return {"id": f"hard-{split}-{index:04d}", "market": market, "ad_text": ad, "truth_fields": truth}


def generate(split, n=200):
    bank, r = templates(), random.Random(SEEDS[split])
    return [case(r, i, split, bank) for i in range(n)]


def false_stated(cases, found):
    out = []
    for c in cases:
        for name, truth in c["truth_fields"].items():
            got = (found.get(c["id"]) or {}).get("fields", {}).get(name) or {}
            if got.get("status") == "stated" and not (truth["status"] == "stated" and run.same_value(got.get("value"), truth["value"])):
                out.append((c, name, truth, got))
    return out


def measure(cases, found):
    cost = [{**c, "truth_fields": {k: v for k, v in c["truth_fields"].items() if k not in ("price", "months")}} for c in cases]
    table = run.field_table(cost, found)
    hit = sum(s[3] for s in table["per_case"].values())
    total = sum(s[4] for s in table["per_case"].values())
    said = sum((found.get(c["id"]) or {}).get("fields", {}).get(n, {}).get("status") == "stated"
               for c in cases for n in c["truth_fields"])
    wrong = len(false_stated(cases, found))
    return [f"{table['f1']:.3f}", run.pct(table["recall"]), str(wrong),
            run.pct(wrong / said) if said else "-", stats.fmt_pct_interval(wrong, said)]


HEADER = ["reader", "cost-term F1", "missing-term recall", "false stated", "share of stated values that are false", "95% Wilson"]


def readers(cases, live, model):
    yield "no-key reader", {c["id"]: regex_reader.extract(c["ad_text"]) for c in cases}
    yield "benchmark regex parser", {c["id"]: baselines.regex_extract(c["ad_text"], c["market"]) for c in cases}
    got = {c["id"]: run.our_extraction(c, live)[0] for c in cases} if model else {c["id"]: None for c in cases}
    yield "model", None if any(v is None for v in got.values()) else got


MODEL_CASES = {"report": 100, "dev": 40}  # the free quota does not cover every case


def report(n=200, live=False):
    out = ["# Harder wording (synthetic)", "",
           "Ads are built from wordings a language model wrote without seeing any parser pattern; the truth is known by "
           "construction. This is not real-world accuracy. Price and months are left out of F1 and recall. "
           "The snippet check in app/extract.py was developed on the dev wordings only, so read the report rows. "
           "The model tables score all three readers on the same first cases.", ""]
    for split in ("report", "dev"):
        cases = generate(split, n)
        for title, part, model in ((f"{len(cases)} cases, no model", cases, False),
                                   (f"first {min(n, MODEL_CASES[split])} cases, with the model", cases[:MODEL_CASES[split]], True)):
            rows = [[name, *measure(part, found)] if found else [name, "not run", "-", "-", "-", "-"]
                    for name, found in readers(part, live, model) if model or name != "model"]
            out += [f"## {split} wordings, {title}, seed {SEEDS[split]}", ""] + run.table(HEADER, rows) + [""]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bench.hard")
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--model", action="store_true", help="allow live model calls")
    parser.add_argument("--out", default=str(ROOT / "results" / "hard.md"))
    args = parser.parse_args(argv)
    text = report(args.n, args.model)
    Path(args.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()

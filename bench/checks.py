"""python -m bench.checks  ->  prints stricter comparisons on the three committed runs (no key, writes nothing)."""
import math

from bench import baselines, run, stats, synthetic

RUNS = (("seed 20261222, n 200, regex extraction", 200, synthetic.SEED, False),
        ("seed 20261222, n 72, model extraction (the first 72 of the same 200 cases)", 72, synthetic.SEED, True),
        ("seed 20261301, n 200, regex extraction", 200, 20261301, False))
ORDERS = 20


def sign_test(a, b):
    """Two-sided exact McNemar p-value for the discordant pairs a and b."""
    n = a + b
    return 1.0 if not n else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n)


def alt_order(result, known):
    return "alt_choice" if not known and "alt_choice" in run.unknown_names(result) else None


def first(case, terms, order, ev):
    """Forced-choice hit after one question, and what was answered."""
    steps = run.ask(case, terms, order, ev)
    term = order(steps[0], {})
    hit = run.forced_verdict(steps[min(1, len(steps) - 1)]) == case["truth"]["decision"]
    return hit, {term: case["true"][term]} if term else {}, steps


def compare(cases, extractions):
    ev, n = run.Evaluator(), len(cases)
    ours, alt, mid, rand = [], [], [], 0
    point = {"zero": [], "mid": []}
    decided = wrong = 0
    for c in cases:
        terms = run.stated_terms(c, extractions[c["id"]])
        hit, known, steps = first(c, terms, run.picker_order, ev)
        ours.append(hit)
        alt.append(first(c, terms, alt_order, ev)[0])
        mid.append(run.point_policy(c, terms, "mid", ev, known)["verdict"] == c["truth"]["decision"])
        for fill, got in point.items():
            got.append(run.point_policy(c, terms, fill, ev, {})["verdict"])
        rand += sum(first(c, terms, run.random_order(f"{i}:{c['id']}"), ev)[0] for i in range(ORDERS)) / ORDERS
        q = run.questions_to_decide(steps)
        if q is not None:
            decided += 1
            wrong += steps[q]["verdict"] != c["truth"]["decision"]
    truth = [c["truth"]["decision"] for c in cases]
    right = lambda got: sum(g == t for g, t in zip(got, truth))
    row = lambda name, k: [name, run.pct(k / n), stats.fmt_pct_interval(k, n)]
    lines = run.table(["decision accuracy", "value", "95% Wilson CI"], [
        row("always answer pay_now, 0 questions", right(["pay_now"] * n)),
        row("missing=0, 0 questions, unused payment dropped", right(point["zero"])),
        row("midpoint fill, 0 questions, unused payment dropped", right(point["mid"])),
        row("ours, 1 question, forced choice", sum(ours)),
        row("always ask what the buyer would do with the money, 1 question, forced choice", sum(alt)),
        [f"random question, 1 question, forced choice (mean of {ORDERS} orders)", run.pct(rand / n), "-"],
        row("midpoint fill given the answer to our question", sum(mid))])
    for name, other in (("always ask about the money", alt), ("midpoint fill given our answer", mid)):
        a, b = sum(x and not y for x, y in zip(ours, other)), sum(y and not x for x, y in zip(ours, other))
        lines.append(f"- ours vs {name}: only ours right {a}, only the other right {b}, exact McNemar p = {sign_test(a, b):.4f}")
    lines.append(f"- definite verdict within {run.MAX_QUESTIONS} questions: {decided} of {n}; false: {wrong} of {decided} "
                 f"(95% Wilson CI {stats.fmt_pct_interval(wrong, decided)})")
    return lines


def cost_terms_f1(cases, extractions):
    """Field F1 without price and months, which every ad states and every method reads."""
    trimmed = [{**c, "truth_fields": {k: v for k, v in c["truth_fields"].items() if k not in ("price", "months")}}
               for c in cases]
    return run.field_table(trimmed, extractions)["f1"]


def main():
    for title, n, seed, model in RUNS:
        cases = synthetic.generate(n, seed)
        found = {"regex parser": {c["id"]: baselines.regex_extract(c["ad_text"], c["market"]) for c in cases}}
        if model:
            found["ours"] = {c["id"]: run.our_extraction(c, False)[0] for c in cases}
            if None in found["ours"].values():
                print(f"\n{title}: NOT RUN (a saved model reply is missing)")
                continue
            direct = {c["id"]: run.saved_call("direct", baselines.direct_prompt(c), baselines.DIRECT_SCHEMA, False, None)[0]
                      for c in cases}
            if None not in direct.values():
                found["model asked directly"] = {c["id"]: baselines.direct_extraction(direct[c["id"]], c["market"])
                                                 for c in cases}
                same = sum(d.get("decision") == "same" for d in direct.values())
                print(f"\nmodel asked directly answered \"same\" in {same} of {n} cases; no case has that truth")
        print(f"\n{title}\n")
        print("\n".join(compare(cases, found["ours" if model else "regex parser"])))
        print("- field F1 without price and months: "
              + ", ".join(f"{name} {cost_terms_f1(cases, got):.3f}" for name, got in found.items()))


if __name__ == "__main__":
    main()

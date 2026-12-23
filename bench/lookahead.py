"""python -m bench.lookahead --seed N  ->  two-question lookahead against the current picker and simple rules."""
import argparse
from contextlib import contextmanager

from app import scenarios
from bench import baselines, run, stats, synthetic


def two_step(rows, grid, unknowns, verdict):
    """Pick the first question by the error left after the best second one."""
    greedy = ORIGINAL(rows, grid, unknowns, verdict)
    terms = [t for t in unknowns if len(grid[t]) > 1]
    if greedy is None or len(terms) < 2:
        return greedy
    split = lambda group, term: [[s for s in group if s["inputs"][term] == v] for v in grid[term]]
    mean_error = lambda groups: sum(map(scenarios._error, groups)) / len(groups)
    best = None
    for position, first in enumerate(terms):
        branches = split(rows, first)
        left = sum(min(mean_error(split(b, second)) for second in terms if second != first)
                   for b in branches) / len(branches)
        key = (round(left, 9), round(-(scenarios._width(rows) - sum(map(scenarios._width, branches)) / len(branches)), 9),
               position)
        if best is None or key < best[0]:
            best = (key, first)
    return {**greedy, "term": best[1], "options": list(grid[best[1]])}


ORIGINAL = scenarios._pick


@contextmanager
def picker(function):
    scenarios._pick = function
    try:
        yield
    finally:
        scenarios._pick = ORIGINAL


def money_first(result, known):
    if not known and "alt_choice" in run.unknown_names(result):
        return "alt_choice"
    return run.picker_order(result, known)


def evaluate(seed, n=200, answers=2):
    """Forced-choice hits per method after `answers` questions."""
    cases = synthetic.generate(n, seed)
    hits = {name: [] for name in ("current picker", "two-step lookahead", "ask about the money first, then current picker",
                                  "midpoint fill given the lookahead's answers")}
    for name, function, order in (("current picker", ORIGINAL, run.picker_order),
                                  ("two-step lookahead", two_step, run.picker_order),
                                  ("ask about the money first, then current picker", ORIGINAL, money_first)):
        with picker(function):
            ev = run.Evaluator()
            for case in cases:
                terms = run.stated_terms(case, baselines.regex_extract(case["ad_text"], case["market"]))
                steps = run.ask(case, terms, order, ev)
                truth = case["truth"]["decision"]
                hits[name].append(run.forced_verdict(steps[min(answers, len(steps) - 1)]) == truth)
                if name == "two-step lookahead":
                    known, state = {}, steps[0]
                    for step in range(min(answers, len(steps) - 1)):
                        term = order(state, known)
                        known[term] = case["true"][term]
                        state = steps[step + 1]
                    point = run.point_policy(case, terms, "mid", ev, known)
                    hits["midpoint fill given the lookahead's answers"].append(point["verdict"] == truth)
    return hits


def report(seed, n=200):
    out = [f"## Seed {seed}, {n} synthetic cases, regex extraction", ""]
    for answers in (1, 2):
        hits = evaluate(seed, n, answers)
        out += [f"Forced-choice decision accuracy after {answers} answer(s)" + (" (primary metric)" if answers == 2 else ""), ""]
        out += run.table(["method", "accuracy", "95% Wilson CI"],
                         [[name, run.pct(sum(h) / n), stats.fmt_pct_interval(sum(h), n)] for name, h in hits.items()])
        base, new = hits["current picker"], hits["two-step lookahead"]
        only_new, only_old = sum(b and not a for a, b in zip(base, new)), sum(a and not b for a, b in zip(base, new))
        out += ["", f"Lookahead right where the current picker is wrong: {only_new}; the reverse: {only_old}.", ""]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bench.lookahead")
    parser.add_argument("--seed", type=int, default=synthetic.SEED)
    parser.add_argument("--n", type=int, default=200)
    print(report(**vars(parser.parse_args(argv))))


if __name__ == "__main__":
    main()

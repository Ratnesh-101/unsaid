# bench/run.py
"""python -m bench.run  ->  bench/results/results.md (results_model.md with --model)"""
import argparse
import hashlib
import json
import os
import random
import re
from pathlib import Path

from app import assumptions, scenarios, vision
from bench import baselines, realset, stats, synthetic
from bench.fields import FIELDS

ROOT = Path(__file__).parent
SAVED = ROOT / "saved"
TOL = 0.005
MAX_QUESTIONS = 10


def model_name():
    return os.environ.get("UNSAID_MODEL") or getattr(vision, "DEFAULT_MODEL", None) \
        or getattr(vision, "MODEL", None) or "default"


def saved_path(kind, prompt, schema):
    # app.extract marks the ad with a random delimiter on every call.
    prompt = re.sub(r"AD-[0-9a-f]{16}", "AD-marker", prompt)
    key = json.dumps([model_name(), prompt, schema], sort_keys=True, ensure_ascii=False)
    return SAVED / kind / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"


def saved_call(kind, prompt, schema, live, call):
    """Reuse a saved raw model reply; call the model only when live. Returns (reply|None, error|None)."""
    path = saved_path(kind, prompt, schema)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["output"], None
    if not live:
        return None, None
    try:
        output = call(prompt, schema)
    except vision.NoKey:
        return None, "no key"
    except (vision.ModelError, ValueError) as e:
        return None, str(e) or type(e).__name__
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"model": model_name(), "output": output}, ensure_ascii=False), encoding="utf-8")
    return output, None


class _NoReply(Exception):
    pass


def our_extraction(case, live):
    """app.extract with its model call served from saved raw replies, so its current
    validation always applies. Not thread safe."""
    from app import extract
    real = vision.complete_json

    def cached(prompt, schema, **_):
        output, error = saved_call("extract", prompt, schema, live, real)
        if output is None:
            raise _NoReply(error)
        return output

    vision.complete_json = cached
    try:
        return extract.extract(text=case["ad_text"]), None
    except _NoReply as e:
        return None, e.args[0]
    except (vision.ModelError, ValueError) as e:
        return None, str(e)
    finally:
        vision.complete_json = real


def direct_output(case, live):
    if not live:
        return None, None
    return saved_call("direct", baselines.direct_prompt(case), baselines.DIRECT_SCHEMA, live, vision.complete_json)


def same_value(a, b):
    if isinstance(b, str):
        return str(a).strip().lower() == b
    try:
        return abs(float(a) - float(b)) <= max(0.01, 1e-4 * abs(float(b))) if abs(b) >= 1 else abs(float(a) - b) <= 5e-4
    except (TypeError, ValueError):
        return False


def score_fields(case, extraction):
    """Counts for one case: tp, fp, fn, missing terms found, missing terms total."""
    tp = fp = fn = found = total = 0
    predicted = (extraction or {}).get("fields", {})
    for name, truth in case["truth_fields"].items():
        p = predicted.get(name) or {}
        said = p.get("status") == "stated"
        ok = said and truth["status"] == "stated" and same_value(p.get("value"), truth["value"])
        tp += ok
        fp += said and not ok
        fn += truth["status"] == "stated" and not ok
        if truth["status"] != "stated":
            total += 1
            found += p.get("status") in ("missing", "ambiguous")
    return tp, fp, fn, found, total


def field_table(cases, extractions):
    tp = fp = fn = found = total = 0
    per_case = {}
    for c in cases:
        s = score_fields(c, extractions.get(c["id"]))
        per_case[c["id"]] = s
        tp, fp, fn, found, total = (x + y for x, y in zip((tp, fp, fn, found, total), s))
    return {"f1": 2 * tp / (2 * tp + fp + fn) if tp else 0.0,
            "recall": found / total if total else None, "per_case": per_case}


def stated_terms(case, extraction):
    terms = {}
    for name in FIELDS[case["market"]]:
        if name in ("price", "months"):
            continue
        f = extraction["fields"].get(name) or {}
        terms[name] = f.get("value") if f.get("status") == "stated" else None
    return terms


class Evaluator:
    def __init__(self):
        self.cache = {}

    def __call__(self, case, terms, known):
        key = (case["id"], json.dumps([terms, known], sort_keys=True, default=str))
        if key not in self.cache:
            offer = {"market": case["market"], "price": case["price"], "months": case["months"], "terms": terms}
            r = scenarios.evaluate(offer, known=dict(known))
            self.cache[key] = {k: r[k] for k in ("verdict", "cost_min", "cost_max", "question", "unknowns",
                                                 "share_pay_now")}
        return self.cache[key]


def point_policy(case, terms, fill, ev, known=None):
    """Fill every unstated term with one number; the user's alternative is the mean of the three midpoints.
    known holds answers already given, so a point baseline can also be scored after a question. Passing it
    (even empty) also drops a payment that cannot matter under waived interest: the engine answers
    "can't tell" when such a payment does not clear the price, which costs the baselines a verdict.
    The committed results were made without this."""
    drop_payment, known = known is not None, known or {}
    terms = {**terms, **{k: v for k, v in known.items() if k != "alt_choice"}}
    merged = assumptions.merged(case["market"], None)
    mid = lambda name: (merged[name]["low"] + merged[name]["high"]) / 2
    price, months = case["price"], case["months"]
    filled = dict(terms)
    for name, value in terms.items():
        if value is not None:
            continue
        if name == "interest_type":
            filled[name] = "waived" if fill == "zero" else "deferred"
        elif name == "monthly_payment":
            high = price / months
            low = min(merged[name]["low"] * price, high)
            filled[name] = high if fill == "zero" else (low + high) / 2
        elif fill == "zero":
            filled[name] = 0.0
        else:
            filled[name] = mid(name) * price if merged[name]["unit"] == "fraction_of_price" else mid(name)
    alts = [f"alt_{known['alt_choice']}"] if "alt_choice" in known else ["alt_savings", "alt_borrow", "alt_card"]
    alt = sum(mid(n) for n in alts) / len(alts)
    if drop_payment and filled.get("interest_type") == "waived":
        filled.pop("monthly_payment", None)
    r = ev(case, filled, {"alt_choice": "borrow", "alt_rate": alt})
    return {"verdict": r["verdict"], "cost": (r["cost_min"] + r["cost_max"]) / 2}


def ask(case, terms, order, ev):
    """Run a question strategy with a simulated user who answers with the hidden true value.
    Returns the result after each number of answers."""
    known, steps = {}, [ev(case, terms, {})]
    while len(steps) <= MAX_QUESTIONS:
        term = order(steps[-1], known)
        if term is None:
            break
        known[term] = case["true"][term]
        steps.append(ev(case, terms, known))
    return steps


def unknown_names(result):
    return [u if isinstance(u, str) else u.get("term") or u.get("name") for u in result["unknowns"]]


def picker_order(result, known):
    q = result["question"]
    return q["term"] if q and q["term"] not in known else None


def cash_order(result, known):
    return "cash_discount" if not known and "cash_discount" in unknown_names(result) else None


def random_order(seed):
    r = random.Random(seed)

    def order(result, known):
        if result["verdict"] != "cant_tell":
            return None
        left = sorted(u for u in unknown_names(result) if u not in known)
        return r.choice(left) if left else None
    return order


def questions_to_decide(steps):
    for i, s in enumerate(steps):
        if s["verdict"] != "cant_tell":
            return i
    return None


def forced_verdict(result):
    """A definite decision even when the engine says \"can't tell\": follow the simulated buyers' majority."""
    if result["verdict"] != "cant_tell":
        return result["verdict"]
    return "pay_now" if result["share_pay_now"] > 0.5 else "plan" if result["share_pay_now"] < 0.5 else "same"


def summarise(case, result):
    truth = case["truth"]
    cost = (result["cost_min"] + result["cost_max"]) / 2
    return {"verdict": result["verdict"], "forced_verdict": forced_verdict(result), "cost": cost,
            "covered": result["cost_min"] - TOL <= truth["total_cost"] <= result["cost_max"] + TOL,
            "width": (result["cost_max"] - result["cost_min"]) / case["price"]}


def downstream(cases, extractions, seed):
    """Per method, per case outcome. All methods see the same extraction."""
    ev = Evaluator()
    rows = {m: {} for m in ("ours", "missing=0", "midpoint fill", "always ask cash price", "random question order")}
    skipped = []
    for c in cases:
        try:
            terms = stated_terms(c, extractions[c["id"]])
            ours = ask(c, terms, picker_order, ev)
            cash = ask(c, terms, cash_order, ev)
            rand = ask(c, terms, random_order(f"{seed}:{c['id']}"), ev)
            zero = point_policy(c, terms, "zero", ev)
            middle = point_policy(c, terms, "mid", ev)
        except (ValueError, KeyError) as e:
            skipped.append(f"{c['id']} ({type(e).__name__}: {e})")
            continue
        rows["missing=0"][c["id"]] = {"at0": zero}
        rows["midpoint fill"][c["id"]] = {"at0": middle}
        for name, steps in (("ours", ours), ("always ask cash price", cash), ("random question order", rand)):
            q = questions_to_decide(steps)
            rows[name][c["id"]] = {"at0": summarise(c, steps[0]), "at1": summarise(c, steps[min(1, len(steps) - 1)]),
                                   "questions": q, "final": steps[-1 if q is None else q]["verdict"]}
    return rows, skipped


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def aggregate(cases, rows):
    by_id = {c["id"]: c for c in cases}
    out = {}
    for method, got in rows.items():
        a = {}
        for at in ("at0", "at1"):
            items = [(by_id[i], g[at]) for i, g in got.items() if at in g]
            if not items:
                continue
            a[at] = {
                "cost_error": mean(abs(x["cost"] - c["truth"]["total_cost"]) / c["price"] for c, x in items),
                "accuracy": mean(x["verdict"] == c["truth"]["decision"] for c, x in items),
                "forced_accuracy": mean(x["forced_verdict"] == c["truth"]["decision"] for c, x in items)
                                   if "forced_verdict" in items[0][1] else None,
                "wrong": mean(x["verdict"] not in ("cant_tell", c["truth"]["decision"]) for c, x in items),
                "coverage": mean(x["covered"] for _, x in items) if "covered" in items[0][1] else None,
                "width": mean(x["width"] for _, x in items) if "width" in items[0][1] else None,
            }
        if method not in ("missing=0", "midpoint fill"):
            q = [g["questions"] for g in got.values()]
            a["decided"] = mean(x is not None for x in q)
            a["mean_q"] = mean(x for x in q if x is not None)
            a["final_accuracy"] = mean(g["final"] == by_id[i]["truth"]["decision"] for i, g in got.items())
            a["decided_accuracy"] = mean(g["final"] == by_id[i]["truth"]["decision"] for i, g in got.items()
                                         if g["questions"] is not None)
        out[method] = a
    return out


def case_losses(cases, rows, fields, direct):
    """Every (baseline, metric) -> case ids where the baseline did better than us."""
    by_id = {c["id"]: c for c in cases}
    losses = {}

    def add(method, metric, cid):
        losses.setdefault((method, metric), []).append(cid)

    ours = rows.get("ours", {})
    for method, got in rows.items():
        if method == "ours":
            continue
        for cid, g in got.items():
            if cid not in ours:
                continue
            c, us = by_id[cid], ours[cid]
            truth = c["truth"]
            for at, label in (("at0", "0 questions"), ("at1", "1 question")):
                if at not in g:
                    continue
                if abs(g[at]["cost"] - truth["total_cost"]) < abs(us[at]["cost"] - truth["total_cost"]) - TOL:
                    add(method, f"cost error, {label}", cid)
                if g[at]["verdict"] == truth["decision"] != us[at]["verdict"]:
                    add(method, f"decision, {label}", cid)
                if g[at].get("covered") and not us[at]["covered"]:
                    add(method, f"range coverage, {label}", cid)
                if "width" in g[at] and g[at]["width"] < us[at]["width"] - 1e-9:
                    add(method, f"range width, {label}", cid)
            if "questions" in g and g["questions"] is not None and \
                    (us["questions"] is None or g["questions"] < us["questions"]):
                add(method, "questions needed", cid)
            if "final" in g and g["final"] == truth["decision"] != us["final"]:
                add(method, "final decision", cid)
    for cid, verdict, cost in direct:
        if cid not in ours:
            continue
        truth, us = by_id[cid]["truth"], ours[cid]["at0"]
        if verdict == truth["decision"] != us["verdict"]:
            add("model asked directly", "decision, 0 questions", cid)
        if cost is not None and abs(cost - truth["total_cost"]) < abs(us["cost"] - truth["total_cost"]) - TOL:
            add("model asked directly", "cost error, 0 questions", cid)
    if "ours" in fields:
        for method, table in fields.items():
            if method == "ours":
                continue
            for cid, s in table["per_case"].items():
                us = fields["ours"]["per_case"][cid]
                if s[1] + s[2] < us[1] + us[2]:
                    add(method, "field errors", cid)
                if s[3] > us[3]:
                    add(method, "missing terms found", cid)
    return losses


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
        ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def aggregate_losses(agg, fields):
    """Metrics where a baseline's average beats ours. Lower is better for error, wrong, width, questions."""
    out = []

    def cmp(method, metric, theirs, ours, higher):
        if theirs is None or ours is None:
            return
        if (theirs > ours + 1e-9) if higher else (theirs < ours - 1e-9):
            fmt = "{:.2f}" if metric == "mean questions when decided" else "{:.4f}"
            out.append(f"- {method} beats us on {metric}: {fmt.format(theirs)} vs {fmt.format(ours)}")

    for method, f in fields.items():
        if method != "ours" and "ours" in fields:
            cmp(method, "field F1", f["f1"], fields["ours"]["f1"], True)
            cmp(method, "missing-term recall", f["recall"], fields["ours"]["recall"], True)
    ours = agg.get("ours", {})
    for method, a in agg.items():
        if method == "ours":
            continue
        for at, label in (("at0", "0 questions"), ("at1", "1 question")):
            if at not in a or at not in ours:
                continue
            for key, name, higher in (("cost_error", "cost error / price", False),
                                      ("accuracy", "decision accuracy", True),
                                      ("forced_accuracy", "forced-choice decision accuracy", True),
                                      ("wrong", "wrong-decision rate", False), ("coverage", "range coverage", True),
                                      ("width", "range width / price", False)):
                cmp(method, f"{name}, {label}", a[at][key], ours[at][key], higher)
        for key, name, higher in (("decided", "share decided", True), ("mean_q", "mean questions when decided", False),
                                  ("final_accuracy", "final decision accuracy (all)", True),
                                  ("decided_accuracy", "accuracy when decided", True)):
            # Mean questions and accuracy when decided are only comparable when the baseline
            # decides at least as many cases.
            if key not in ("mean_q", "decided_accuracy") or a.get("decided", 0) >= ours.get("decided", 0):
                cmp(method, name, a.get(key), ours.get(key), higher)
    return out


def run_synthetic(n, seed, live):
    cases = synthetic.generate(n, seed)
    regex = {c["id"]: baselines.regex_extract(c["ad_text"], c["market"]) for c in cases}
    fields = {"regex parser": field_table(cases, regex)}
    model_ex, notes = {}, []
    errors = 0
    for c in cases:
        out, err = our_extraction(c, live)
        if err == "no key":
            break
        errors += err is not None
        if out is not None:
            model_ex[c["id"]] = out
    if model_ex and len(model_ex) + errors == n:
        fields["ours"] = field_table(cases, model_ex)
        source, extractions = "model", {c["id"]: model_ex.get(c["id"]) for c in cases}
        extractions = {k: v or {"fields": {}} for k, v in extractions.items()}
        notes.append(f"Model extraction ({model_name()}): {errors} of {n} calls failed; failures count as nothing extracted.")
    else:
        source, extractions = "regex parser", regex
        notes.append(f"Our model extractor: NOT RUN (saved outputs for {len(model_ex)} of {n} cases; "
                     "needs a key and --model). Downstream rows use the regex parser's extraction, "
                     "so they compare missing-term handling and question choice only.")

    direct, direct_fields, attempted = [], {}, 0
    for c in cases:
        out, err = direct_output(c, live)
        if err == "no key":
            break
        attempted += 1 if live else 0
        if out is not None:
            direct.append((c["id"], out.get("decision"), out.get("total_cost")))
            direct_fields[c["id"]] = baselines.direct_extraction(out, c["market"])
    if live and direct and attempted == n:
        fields["model asked directly"] = field_table(cases, direct_fields)
        by_id = {c["id"]: c for c in cases}
        direct_row = (
            mean(abs(x - by_id[i]["truth"]["total_cost"]) / by_id[i]["price"] for i, _, x in direct if x is not None),
            sum(v == by_id[i]["truth"]["decision"] for i, v, _ in direct) / n,
            sum(v not in ("cant_tell", by_id[i]["truth"]["decision"]) for i, v, _ in direct) / n)
        notes.append(f"Model asked directly: answered {len(direct)} of {n}; unanswered count as not correct.")
    else:
        direct, direct_row = [], None
        notes.append("Model asked directly: NOT RUN (needs GEMINI_API_KEY and --model).")

    rows, skipped = downstream(cases, extractions, seed)
    if skipped:
        notes.append(f"{len(skipped)} cases could not be evaluated and are excluded from all downstream rows: "
                     + "; ".join(skipped))
    return cases, fields, rows, direct, direct_row, source, notes


def ci_table(cases, rows, direct_row):
    by_id = {c["id"]: c for c in cases}
    n_cases = len(cases)
    out = []

    def truth_of(cid):
        return by_id[cid]["truth"]["decision"]

    def add(method, metric, k, n):
        if n <= 0:
            return
        out.append(
            [method, metric, n, f"{100.0 * k / n:.1f}%", stats.fmt_pct_interval(k, n)]
        )

    for method, method_rows in rows.items():
        items = [(cid, r) for cid, r in method_rows.items() if cid in by_id]

        add(
            method,
            "at0 accuracy",
            sum(1 for cid, r in items if r["at0"]["verdict"] == truth_of(cid)),
            len(items),
        )

        forced0 = [(cid, r) for cid, r in items if "forced_verdict" in r["at0"]]
        add(
            method,
            "at0 forced accuracy",
            sum(1 for cid, r in forced0 if r["at0"]["forced_verdict"] == truth_of(cid)),
            len(forced0),
        )

        at1 = [(cid, r) for cid, r in items if "at1" in r]
        add(
            method,
            "at1 accuracy",
            sum(1 for cid, r in at1 if r["at1"]["verdict"] == truth_of(cid)),
            len(at1),
        )
        forced1 = [(cid, r) for cid, r in at1 if "forced_verdict" in r["at1"]]
        add(
            method,
            "at1 forced accuracy",
            sum(1 for cid, r in forced1 if r["at1"]["forced_verdict"] == truth_of(cid)),
            len(forced1),
        )

        if any("questions" in r for _, r in items):
            decided = [(cid, r) for cid, r in items if r["questions"] is not None]
            add(method, "decided", len(decided), len(items))
            add(
                method,
                "accuracy (all)",
                sum(1 for cid, r in items if r["final"] == truth_of(cid)),
                len(items),
            )
            add(
                method,
                "accuracy when decided",
                sum(1 for cid, r in decided if r["final"] == truth_of(cid)),
                len(decided),
            )

    if direct_row is not None:
        _, acc, wrong = direct_row
        add("model asked directly", "accuracy", round(acc * n_cases), n_cases)
        add("model asked directly", "wrong", round(wrong * n_cases), n_cases)

    return table(["method", "metric", "n", "value", "95% Wilson CI"], out)


def report(n, seed, live):
    cases, fields, rows, direct, direct_row, source, notes = run_synthetic(n, seed, live)
    agg = aggregate(cases, rows)
    outside = sum(bool(c["outside"]) for c in cases)
    lines = [
        "# OfferBench results", "",
        "## Synthetic stress set",
        "",
        f"{n} SYNTHETIC cases, seed {seed}; {outside} have at least one true value outside the app's assumption ranges.",
        "Ground truth is our own engine applied to the hidden true values. These numbers measure behaviour on "
        "synthetic cases only, NOT real-world accuracy. Circularity: the ad text is rendered from a few templates, "
        "which flatters parsers (the regex parser and the templates were written together), and the engine scores itself.",
        "Price, months are given to every method as the buyer's inputs. Simulated users answer questions with the true value.",
        "", *[f"- {x}" for x in notes], "",
        "### Extraction", "",
    ]
    names = ["ours", "regex parser", "model asked directly"]
    lines += table(["method", "field F1", "missing-term recall"],
                   [[m, f"{fields[m]['f1']:.3f}", pct(fields[m]["recall"])] if m in fields else [m, "not run", "not run"]
                    for m in names])
    lines += ["", f"### Estimates and decisions (extraction: {source})", "",
              "Cost error and range width are fractions of the price. Accuracy counts \"can't tell\" as not correct; "
              "wrong = a definite verdict that is false. Forced-choice accuracy forces a decision from the simulated "
              "buyers' pay-now share whenever the engine says \"can't tell\" (point baselines and the model asked "
              "directly have no such grid). Point baselines have no range.", ""]
    body = []
    for method, a in agg.items():
        for at, q in (("at0", 0), ("at1", 1)):
            if at in a and not (at == "at1" and method not in ("ours", "always ask cash price", "random question order")):
                x = a[at]
                body.append([method, q, f"{x['cost_error']:.4f}", pct(x["accuracy"]), pct(x["forced_accuracy"]),
                             pct(x["wrong"]), pct(x["coverage"]), "-" if x["width"] is None else f"{x['width']:.4f}"])
    body.append(["model asked directly", 0] + ([f"{direct_row[0]:.4f}" if direct_row[0] is not None else "-",
                pct(direct_row[1]), "-", pct(direct_row[2]), "-", "-"] if direct_row else ["not run"] * 6))
    lines += table(["method", "questions", "cost error", "decision accuracy", "forced-choice accuracy", "wrong",
                    "range coverage", "range width"], body)
    lines += ["", "### Questions needed for a definite verdict", ""]
    lines += table(["method", "decided", "mean questions when decided", "accuracy (all)", "accuracy when decided"],
                   [[m, pct(a["decided"]), "-" if a["mean_q"] is None else f"{a['mean_q']:.2f}",
                     pct(a["final_accuracy"]), pct(a["decided_accuracy"])]
                    for m, a in agg.items() if "decided" in a])
    lines += ["", "### 95% Wilson confidence intervals", ""]
    lines += ci_table(cases, rows, direct_row)
    lines += ["", "\"Always ask cash price\" asks that one question only. \"Accuracy (all)\" counts undecided cases "
              "as incorrect; \"accuracy when decided\" only counts the cases a method decided.", "",
              "### Our ranges by whether the case has an out-of-range true value", ""]
    split = []
    for label, flag in (("all values in range", False), ("some value outside", True)):
        got = [rows["ours"][c["id"]]["at0"] for c in cases if bool(c["outside"]) == flag and c["id"] in rows["ours"]]
        split.append([label, len(got), pct(mean(g["covered"] for g in got)),
                      "-" if not got else f"{mean(g['width'] for g in got):.4f}"])
    lines += table(["cases", "n", "range coverage", "range width"], split)
    agg_losses = aggregate_losses(agg, fields)
    if direct_row and "ours" in agg:
        u = agg["ours"]["at0"]
        for name, theirs, ours, higher in (("cost error / price", direct_row[0], u["cost_error"], False),
                                           ("decision accuracy", direct_row[1], u["accuracy"], True),
                                           ("wrong-decision rate", direct_row[2], u["wrong"], False)):
            if theirs is not None and (theirs > ours if higher else theirs < ours):
                agg_losses.append(f"- model asked directly beats us on {name}: {theirs:.4f} vs {ours:.4f}")
    lines += ["", "### Where a baseline beats us (averages)", "", *(agg_losses or ["None among the methods run."])]
    losses = case_losses(cases, rows, fields, direct)
    lines += ["", "### Where a baseline beats us (every case)", ""]
    lines += [f"- {m} | {metric} | {len(ids)} cases: {', '.join(ids)}" for (m, metric), ids in sorted(losses.items())] \
        or ["None among the methods run."]
    return "\n".join(lines) + "\n"


def real_report(split, live, allow_heldout):
    cases, total, bad = realset.cases(split, allow_heldout)
    title = "Real offers: " + ("HELD-OUT set" if split == "heldout" else "development set")
    lines = ["", f"## {title}", "", f"{len(cases)} of {total} slots filled and checked."]
    lines += [f"- {i} skipped: {'; '.join(p)}" for i, p in bad.items()]
    if not cases:
        return "\n".join(lines + ["NOT RUN: no collected offers (see bench/offers/COLLECTING.md)."]) + "\n"
    tables = {"regex parser": field_table(cases, {c["id"]: baselines.regex_extract(c["ad_text"], c["market"])
                                                  for c in cases})}
    ours, direct = {}, {}
    for c in cases:
        out, _ = our_extraction(c, live)
        if out is not None:
            ours[c["id"]] = out
        out, _ = direct_output(c, live)
        if out is not None:
            direct[c["id"]] = baselines.direct_extraction(out, c["market"])
    for name, got in (("ours", ours), ("model asked directly", direct)):
        if len(got) == len(cases):
            tables[name] = field_table(cases, got)
    lines += [""] + table(["method", "field F1", "missing-term recall"], [
        [m, f"{tables[m]['f1']:.3f}", pct(tables[m]["recall"])] if m in tables else [m, "not run", "not run"]
        for m in ("ours", "regex parser", "model asked directly")])
    losses = case_losses(cases, {}, tables, [])
    lines += [""] + [f"- {m} beats us | {metric}: {', '.join(ids)}" for (m, metric), ids in sorted(losses.items())]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=200, help="synthetic cases")
    p.add_argument("--seed", type=int, default=synthetic.SEED)
    p.add_argument("--model", action="store_true", help="allow live model calls (needs GEMINI_API_KEY)")
    p.add_argument("--heldout", action="store_true", help="also score the held-out real offers (final run only)")
    p.add_argument("--out", type=Path, default=ROOT / "results")
    args = p.parse_args(argv)
    text = report(args.n, args.seed, args.model) + real_report("dev", args.model, False)
    if args.heldout:
        print("HELD-OUT set requested with --heldout. Do not tune ranges or prompts after reading it.")
        text += real_report("heldout", args.model, True)
    else:
        text += "\n## Real offers: held-out set\n\nNot read. It is only scored with the explicit --heldout flag.\n"
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"results{'_model' if args.model else ''}{'_heldout' if args.heldout else ''}.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(text.split("### Where a baseline beats us (every case)")[0])
    print(f"Full table written to {path}")


if __name__ == "__main__":
    main()

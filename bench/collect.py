"""Fill and score development offers by hand.

  python -m bench.collect list
  python -m bench.collect fill dev-01
  python -m bench.collect confirm dev-01
  python -m bench.collect score [--model]

Nothing is pre-filled. The held-out file is never opened.
"""
import argparse
import datetime
import json
import random

from app import regex_reader
from bench import baselines, realset, run, stats
from bench.fields import FIELDS

SECOND = ("checked_by is empty", "checked_on is empty")
STATUS = {"s": "stated", "m": "missing", "a": "ambiguous"}
MONEY_HINT = "a number"
HINT = {"bank_rate": "a fraction, 16% is 0.16", "apr": "a fraction, 29.99% is 0.2999",
        "interest_type": "deferred or waived", "months": "a whole number"}


def path():
    return realset.DIR / "dev.json"


def save(offers):
    rows = ",\n".join("  " + json.dumps(o, ensure_ascii=False) for o in offers)
    path().write_text('{"split": "dev", "offers": [\n' + rows + "\n]}\n", encoding="utf-8", newline="\n")


def find(offers, slot):
    for offer in offers:
        if offer["id"] == slot:
            return offer
    raise SystemExit(f"no development slot called {slot}")


def paste(ask, say):
    say("Paste the ad text exactly, footnotes included. End with a line holding only a full stop.")
    lines = []
    while (line := ask("")) != ".":
        lines.append(line)
    return "\n".join(lines).strip()


def number(raw):
    try:
        value = float(raw.replace(",", ""))
    except ValueError:
        return raw
    return int(value) if value == int(value) else value


def fill(slot, ask=input, say=print):
    offers = realset.load("dev")
    offer = find(offers, slot)
    if not realset.is_empty(offer) and ask(f"{slot} already has content. Overwrite? [y/N] ").lower() != "y":
        return False
    draft = json.loads(json.dumps(offer))
    say(f"{slot}: market {draft['market']}")
    for key in ("url", "source_title", "offer_date"):
        draft[key] = ask(f"{key}: ").strip()
    draft["collected_on"] = datetime.date.today().isoformat()
    draft["filled_by"] = ask("your name: ").strip()
    draft["checked_by"] = draft["checked_on"] = ""
    draft["ad_text"] = paste(ask, say)
    for name in FIELDS[draft["market"]]:
        status = ""
        while status not in STATUS:
            status = ask(f"{name}: [s]tated, [m]issing or [a]mbiguous? ").strip().lower()[:1]
        field = {"status": STATUS[status], "value": None, "snippet": None}
        if status == "s":
            field["value"] = number(ask(f"  value ({HINT.get(name, MONEY_HINT)}): ").strip())
        if status != "m":
            field["snippet"] = ask("  exact words from the ad: ").strip() or None
        draft["fields"][name] = field
    found = [p for p in realset.problems(draft) if p not in SECOND]
    if not draft["filled_by"]:
        found.append("your name is empty")
    if found:
        say("Not saved:\n  " + "\n  ".join(found))
        return False
    offers[offers.index(offer)] = draft
    save(offers)
    say(f"Saved {slot}. It counts once a second person runs: python -m bench.collect confirm {slot}")
    return True


def confirm(slot, ask=input, say=print):
    offers = realset.load("dev")
    offer = find(offers, slot)
    if realset.is_empty(offer):
        say(f"{slot} is empty")
        return False
    say(f"{offer['url']}\n\n{offer['ad_text']}\n")
    for name, f in offer["fields"].items():
        say(f"  {name}: {f['status']}" + (f" = {f['value']}" if f["value"] is not None else "")
            + (f'  "{f["snippet"]}"' if f["snippet"] else ""))
    name = ask("your name: ").strip()
    if not name or name.lower() == offer.get("filled_by", "").lower():
        say("Not saved: a second person, with a name, has to confirm.")
        return False
    if ask("Every field matches the source page? [y/N] ").lower() != "y":
        say("Not saved.")
        return False
    offer["checked_by"], offer["checked_on"] = name, datetime.date.today().isoformat()
    found = realset.problems(offer)
    if found:
        say("Not saved:\n  " + "\n  ".join(found))
        return False
    save(offers)
    say(f"Confirmed {slot}.")
    return True


def cost_only(cases):
    return [{**c, "truth_fields": {k: v for k, v in c["truth_fields"].items() if k not in ("price", "months")}}
            for c in cases]


def interval(cases, found, rounds=2000):
    """95% bootstrap interval of field F1, resampling whole offers."""
    r = random.Random(0)
    values = sorted(run.field_table([r.choice(cases) for _ in cases], found)["f1"] for _ in range(rounds))
    return values[int(0.025 * rounds)], values[int(0.975 * rounds) - 1]


def misses(case, extraction):
    out = []
    for name, truth in case["truth_fields"].items():
        got = (extraction or {}).get("fields", {}).get(name) or {"status": "nothing", "value": None}
        said = got.get("status") == "stated"
        if said and not (truth["status"] == "stated" and run.same_value(got.get("value"), truth["value"])):
            out.append((case["id"], name, "FALSE STATED", truth["status"], truth["value"], got.get("value")))
        elif not said and truth["status"] == "stated":
            out.append((case["id"], name, "not found", "stated", truth["value"], got.get("status")))
    return out


def readers(cases, live):
    yield "no-key reader", {c["id"]: regex_reader.extract(c["ad_text"]) for c in cases}
    yield "benchmark regex parser", {c["id"]: baselines.regex_extract(c["ad_text"], c["market"]) for c in cases}
    got = {c["id"]: run.our_extraction(c, live)[0] for c in cases}
    yield "model", None if any(v is None for v in got.values()) else got


def score(live=False, say=print):
    cases, slots, bad = realset.cases("dev")
    say(f"{len(cases)} of {slots} development offers are filled and confirmed.")
    for slot, found in bad.items():
        say(f"  not counted, {slot}: {'; '.join(found)}")
    if not cases:
        return
    if len(cases) < 10:
        say(f"n = {len(cases)} is very small: treat every figure as anecdote, not a measurement.")
    cases, rows, listed = cost_only(cases), [], []
    for name, found in readers(cases, live):
        if found is None:
            rows.append([name, "not run", "-", "-", "-", "-"])
            continue
        table = run.field_table(cases, found)
        hit = sum(s[3] for s in table["per_case"].values())
        total = sum(s[4] for s in table["per_case"].values())
        low, high = interval(cases, found)
        wrong = [m for c in cases for m in misses(c, found[c["id"]])]
        rows.append([name, f"{table['f1']:.3f}", f"{low:.3f}..{high:.3f}" if len(cases) > 1 else "-",
                     run.pct(table["recall"]) if total else "-", stats.fmt_pct_interval(hit, total),
                     str(sum(m[2] == "FALSE STATED" for m in wrong))])
        listed += [[name, *map(str, m)] for m in wrong]
    say("\nCost terms only (price and months left out).\n")
    say("\n".join(run.table(["reader", "field F1", "95% bootstrap", "missing-term recall", "95% Wilson",
                             "false stated"], rows)))
    say("\nEvery miss\n")
    say("\n".join(run.table(["reader", "offer", "term", "kind", "truth", "true value", "reader said"], listed))
        if listed else "none")


def leads(say=print):
    for offer in realset.load("dev"):
        state = "empty" if realset.is_empty(offer) else "; ".join(realset.problems(offer)) or "confirmed"
        say(f"{offer['id']} {offer['market']}: {state}")
    say("\nLeads to check by hand (not data): bench/offers/CANDIDATES.md and WORKSHEET.md")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bench.collect")
    parser.add_argument("command", choices=["list", "fill", "confirm", "score"])
    parser.add_argument("slot", nargs="?")
    parser.add_argument("--model", action="store_true", help="allow live model calls")
    args = parser.parse_args(argv)
    if args.command in ("fill", "confirm"):
        if not args.slot:
            parser.error("give a slot, for example dev-01")
        {"fill": fill, "confirm": confirm}[args.command](args.slot)
    elif args.command == "score":
        score(args.model)
    else:
        leads()


if __name__ == "__main__":
    main()

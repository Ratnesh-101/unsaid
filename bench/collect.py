"""Fill and score development offers by hand.

  python -m bench.collect list
  python -m bench.collect fill dev-01
  python -m bench.collect confirm dev-01
  python -m bench.collect score [--model]

Nothing is pre-filled. The held-out file is never opened.
An unfinished fill is kept as a draft in bench/offers/drafts and never counts as an offer.
"""
import argparse
import datetime
import json
import math
import random
import re

from app import regex_reader
from bench import baselines, realset, run, stats
from bench.fields import FIELDS

SECOND = ("checked_by is empty", "checked_on is empty")
STATUS = {"s": "stated", "m": "missing", "a": "ambiguous"}
MONEY_HINT = "a number"
HINT = {"bank_rate": "a fraction, 16% is 0.16", "apr": "a fraction, 29.99% is 0.2999",
        "interest_type": "deferred or waived", "months": "a whole number"}
RATES = ("bank_rate", "apr")
CURRENCY = {"IN": "₹", "US": "$"}
REDO_AD = "!ad"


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


def draft_path(slot):
    return realset.DIR / "drafts" / f"{slot}.json"


def keep(slot, state):
    draft_path(slot).parent.mkdir(exist_ok=True)
    draft_path(slot).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def paste(ask, say, lines, on_line):
    say("Paste the ad text exactly, footnotes included. End with a line holding only a full stop.")
    while True:
        while (line := ask("")) != ".":
            lines.append(line)
            on_line()
        if text := "\n".join(lines).strip():
            return text
        say("The ad text is empty.")
        lines.clear()


def number(raw, name="", market=""):
    """Return (value, problem). Rates are fractions; a % sign is only read for rate fields."""
    text = raw.strip()
    if market and text.startswith(CURRENCY[market]) and name not in RATES + ("months",):
        text = text[1:].strip()
    percent = text.endswith("%")
    if percent:
        if name not in RATES:
            return None, "a percentage only fits a rate field"
        text = text[:-1].strip()
    if "," in text and not re.fullmatch(r"\d{1,3}(,\d{2,3})*(\.\d+)?", text):
        return None, "check where the commas are"
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        return None, "that is not a number"
    if not math.isfinite(value) or value < 0:
        return None, "give a number of 0 or more"
    if percent:
        value = round(value / 100, 10)
    if name in RATES and value > 1:
        return None, "give a fraction (16% is 0.16) or add the % sign"
    if name == "months" and (value < 1 or value != int(value)):
        return None, "give a whole number of months"
    return (int(value) if value == int(value) else value), None


def value_for(name, market, ask, say):
    while True:
        raw = ask(f"  value ({HINT.get(name, MONEY_HINT)}): ").strip()
        if name == "interest_type":
            if raw.lower() in ("deferred", "waived"):
                return raw.lower()
            say("  Type deferred or waived.")
            continue
        value, problem = number(raw, name, market)
        if problem:
            say(f"  Not accepted: {problem}.")
        elif raw == str(value) or ask(f"  read as {value}, correct? [y/N] ").strip().lower() == "y":
            return value


def snippet_for(status, draft, ask, say):
    """Return the quoted words, or REDO_AD when the ad text itself needs typing again."""
    while True:
        words = ask(f"  exact words from the ad (or {REDO_AD} to paste the ad again): ").strip()
        if words == REDO_AD:
            return REDO_AD
        if status != "s":
            return words or None
        if words and " ".join(words.split()) in " ".join(draft["ad_text"].split()):
            return words
        say("  A stated term needs words that are in the ad text.")


def required(prompt, ask, say):
    while not (answer := ask(prompt).strip()):
        say("This cannot be empty.")
    return answer


def resume(slot, offer, ask, say):
    if not draft_path(slot).exists():
        return None
    try:
        state = json.loads(draft_path(slot).read_text(encoding="utf-8"))
        if state["offer"]["id"] != slot or state["offer"]["market"] != offer["market"]:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        say(f"The draft for {slot} cannot be read, so it is ignored.")
        return None
    if ask(f"Resume the draft for {slot}? [Y/n] ").strip().lower() == "n":
        return None
    return state


def fill(slot, ask=input, say=print):
    offers = realset.load("dev")
    offer = find(offers, slot)
    if not realset.is_empty(offer) and ask(f"{slot} already has content. Overwrite? [y/N] ").lower() != "y":
        return False
    state = resume(slot, offer, ask, say)
    if state is None:
        draft = json.loads(json.dumps(offer))
        for key in realset.META:
            draft[key] = ""
        for name in draft["fields"]:
            draft["fields"][name] = {"status": "", "value": None, "snippet": None}
        draft.pop("filled_by", None)
        state = {"offer": draft, "ad_lines": []}
    draft = state["offer"]
    say(f"{slot}: market {draft['market']}. Every answer is saved as you go; Ctrl+C stops and keeps the draft.")
    for key in ("url", "source_title", "offer_date", "filled_by"):
        if not draft.get(key):
            draft[key] = required("your name: " if key == "filled_by" else f"{key}: ", ask, say)
            keep(slot, state)
    draft["collected_on"] = draft["collected_on"] or datetime.date.today().isoformat()
    names = FIELDS[draft["market"]]
    while True:
        if not draft["ad_text"]:
            draft["ad_text"] = paste(ask, say, state["ad_lines"], lambda: keep(slot, state))
            keep(slot, state)
        name = next((n for n in names if not draft["fields"][n]["status"]), None)
        if name is None:
            break
        status = ""
        while status not in STATUS:
            status = ask(f"{name}: [s]tated, [m]issing or [a]mbiguous? ").strip().lower()[:1]
        field = {"status": STATUS[status], "value": None, "snippet": None}
        if status == "s":
            field["value"] = value_for(name, draft["market"], ask, say)
        if status != "m":
            field["snippet"] = snippet_for(status, draft, ask, say)
        if field["snippet"] == REDO_AD:
            draft["ad_text"], state["ad_lines"] = "", []
            for done in draft["fields"].values():
                if done["snippet"]:
                    done.update(status="", value=None, snippet=None)
        else:
            draft["fields"][name] = field
        keep(slot, state)
    found = [p for p in realset.problems(draft) if p not in SECOND]
    if found:
        say("Not saved, the draft is kept:\n  " + "\n  ".join(found))
        return False
    offers[offers.index(offer)] = draft
    save(offers)
    draft_path(slot).unlink(missing_ok=True)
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
        try:
            {"fill": fill, "confirm": confirm}[args.command](args.slot)
        except (KeyboardInterrupt, EOFError):
            kept = draft_path(args.slot).exists()
            print("\nStopped." + (f" Run fill {args.slot} again to resume." if kept else ""))
    elif args.command == "score":
        score(args.model)
    else:
        leads()


if __name__ == "__main__":
    main()

"""Loader for the hand-collected public offers. Held-out offers need an explicit flag."""
import json
from pathlib import Path

from bench.fields import FIELDS

DIR = Path(__file__).parent / "offers"
META = ["url", "source_title", "offer_date", "collected_on", "ad_text", "checked_by", "checked_on"]
STATUSES = {"stated", "missing", "ambiguous"}


class HeldOutLocked(Exception):
    pass


def load(split, allow_heldout=False):
    if split not in ("dev", "heldout"):
        raise ValueError(f"unknown split {split}")
    if split == "heldout" and not allow_heldout:
        raise HeldOutLocked("held-out offers are only read with the explicit --heldout flag")
    return json.loads((DIR / f"{split}.json").read_text(encoding="utf-8"))["offers"]


def is_empty(offer):
    return not any(offer.get(k) for k in META) and not any(f["status"] for f in offer["fields"].values())


def problems(offer):
    out = [f"{k} is empty" for k in META if not offer.get(k)]
    if set(offer["fields"]) != set(FIELDS[offer["market"]]):
        out.append("field names do not match the market")
    for name, f in offer["fields"].items():
        if f["status"] not in STATUSES:
            out.append(f"{name}: status must be stated, missing or ambiguous")
        elif f["status"] == "stated" and (f["value"] is None or not f["snippet"]):
            out.append(f"{name}: stated needs a value and a snippet")
    return out


def cases(split, allow_heldout=False):
    """Return (ready cases, total slots, problems for partly filled slots)."""
    offers = load(split, allow_heldout)
    ready, bad = [], {}
    for offer in offers:
        if is_empty(offer):
            continue
        p = problems(offer)
        if p:
            bad[offer["id"]] = p
            continue
        ready.append({"id": offer["id"], "market": offer["market"], "ad_text": offer["ad_text"],
                      "truth_fields": offer["fields"]})
    return ready, len(offers), bad

import copy
import json
import math
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "assumptions.v1.json"
TERMS = {
    "IN": ("fee", "bank_rate", "cash_discount", "alt_savings", "alt_borrow", "alt_card"),
    "US": ("fee", "apr", "monthly_payment", "cash_discount", "alt_savings", "alt_borrow", "alt_card"),
}
LIMITS = {"money": 1e12, "fraction_of_price": 1.0, "annual_rate": 100.0, "rate": 100.0}
OPEN_HIGH = ("US", "monthly_payment")


def _check(market, term, entry):
    unit = entry.get("unit")
    if unit not in LIMITS:
        raise ValueError(f"{term}: unknown unit")
    for side in ("low", "high"):
        value = entry.get(side)
        if value is None and side == "high" and (market, term) == OPEN_HIGH:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{term}: {side} must be a number")
        if not 0 <= value <= LIMITS[unit]:
            raise ValueError(f"{term}: {side} out of range")
    if entry["high"] is not None and entry["low"] > entry["high"]:
        raise ValueError(f"{term}: low is above high")


def load(path=DEFAULT_PATH):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict) or doc.get("version") != "1" or not isinstance(doc.get("markets"), dict):
        raise ValueError("unsupported assumptions file")
    for market, terms in TERMS.items():
        entries = doc["markets"].get(market)
        if not isinstance(entries, dict) or set(entries) != set(terms):
            raise ValueError(f"{market}: wrong set of terms")
        for term, entry in entries.items():
            if not isinstance(entry, dict) or not {"source_url", "date", "status", "note"} <= set(entry):
                raise ValueError(f"{term}: incomplete entry")
            _check(market, term, entry)
    return doc


def merged(market, overrides=None, path=DEFAULT_PATH):
    if market not in TERMS:
        raise ValueError("market must be IN or US")
    entries = copy.deepcopy(load(path)["markets"][market])
    if overrides is None:
        return entries
    if not isinstance(overrides, dict):
        raise ValueError("overrides must be an object")
    for term, edit in overrides.items():
        if term not in entries:
            raise ValueError(f"unknown term: {term}")
        if not isinstance(edit, dict) or not edit or not set(edit) <= {"low", "high"}:
            raise ValueError(f"{term}: expected low and/or high")
        for value in edit.values():
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f"{term}: value must be finite")
        entry = {**entries[term], **edit}
        _check(market, term, entry)
        entry["status"] = "edited by you"
        entries[term] = entry
    return entries

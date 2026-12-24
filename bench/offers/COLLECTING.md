# Collecting real offers

`dev.json` (25 slots) and `heldout.json` (15 slots) are empty templates. Fill them only with offers you saw yourself. Never write, paraphrase or generate one.

For each slot:

1. Find a public "0%" or "no-cost EMI" offer (retailer page, lender page, printed leaflet). The market is preset: `IN` or `US`.
2. `url`: the page address. `source_title`: seller or lender and page title. `offer_date`: date shown on the offer, or the date you saw it if none is shown. `collected_on`: today, YYYY-MM-DD. Keep a screenshot outside the repo.
3. `ad_text`: the offer wording copied exactly, including footnotes shown on the same page. No personal data.
4. For every field set `status` to `stated`, `missing` or `ambiguous`. A stated field also needs `value` and the exact `snippet` it came from. Use money amounts for `price`, `fee`, `cash_discount` and `monthly_payment`; fractions for `bank_rate` and `apr` (16% is 0.16); `deferred` or `waived` for `interest_type`. A term the ad does not give is `missing`, never 0.
5. A second person checks every field against the source and records `checked_by` and `checked_on`.

Splits:

- Assign offers to `dev` or `heldout` before looking at any output, and mix sellers across both.
- Tune ranges, prompts and parsers on `dev` only. The held-out file is read only by `python -m bench.run --heldout`. Run it once, after everything is frozen, and report that run whatever it shows. If anything is changed afterwards, those offers no longer count as held out.

These offers score extraction only (field F1, missing-term recall). Cost and decision accuracy would need the true value of every undisclosed term, which the ad does not give.

## The quick way

`python -m bench.collect list` shows the development slots. `fill dev-01` asks for each item, asks again for any answer it cannot accept, and saves only a slot that passes the checks. Answers are kept in a draft (`bench/offers/drafts/`, ignored by git), so you can stop with Ctrl+C and run `fill` again. A draft never counts as an offer. A second person runs `confirm dev-01`, and only then does the offer count. `score` compares the readers on confirmed offers (`--model` allows live model calls). Nothing is pre-filled.

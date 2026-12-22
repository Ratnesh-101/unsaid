# Unsaid: what the 0% offer leaves out

## Inspiration

"0%" and "no-cost EMI" offers state a headline and leave the cost terms in the fine print. The app is built around one question: which terms does the ad not state, and how much could they cost? The app says "not stated" rather than fill a gap with a guess.

## What it does

- **Reads an offer.** You paste ad text, or upload a PNG, JPEG or WebP image of an offer (up to 5 MB). Sample offers (`us-deferred`, `in-nocost`, `disclosed-cheap`) work without any key.
- **Extracts terms.** For each cost term (price, plan length, fee, interest rate or APR, deferred or waived interest, monthly payment, cash discount) the extractor reports `stated`, `missing` or `ambiguous`, with the snippet it came from. A missing term is never treated as zero.
- **Shows the blanks.** The fine print view lists the terms the ad does not state, with blank-filled wording you could check against a lender's terms.
- **Asks one question.** The picker targets decision error first: it chooses the unknown term whose answer most reduces expected decision error, `min(p, 1 - p)`, across the scenario grid, breaking ties by extra-cost range narrowing, and asks about that one.
- **Says when paying now is cheaper.** It compares the plan's present value with the cash price for each combination of assumed values, and reports a verdict: pay now, the plan, the same, or "can't tell" when the scenarios disagree.
- **Pre-publish check.** `/precheck` takes offer copy from a business, lists the cost terms it does not state, gives an assumed cost range for each, and suggests wording with blanks. For Indian offers it cites two RBI documents with paragraph numbers and scope notes. It is not legal advice and says so on the page.

## How we built it

- **Plain Python does all the maths.** `app/engine.py` holds the schedules (an Indian EMI schedule with GST on interest and the fee, and a US deferred-interest schedule), present value, break-even discount and nominal APR. The extractor (`app/extract.py`) only reports terms and never calculates costs.
- **Scenario grid.** `app/scenarios.py` enumerates evenly spaced values for each unknown term, using the ranges in `data/assumptions.v1.json`, and weights every combination equally. The output is labelled as weighting, not probability.
- **Validation.** Model output is checked against a schema, snippets must appear in the pasted text, out-of-range values are dropped, and a discount at or above the price is marked ambiguous.
- **Web layer.** FastAPI in `app/main.py`, with plain HTML, CSS, JavaScript and inline SVG in `static/`. No frontend framework and no database.
- **Tests.** pytest suites in `tests/` cover the engine, scenarios, extraction, API and benchmark code. Test result: `266 passed` (from `python -m pytest -q`).
- **Benchmark harness.** `bench/` compares the extractor, a regex parser and simple baselines on a synthetic set, and saves direct model replies under `bench/saved/direct`.

## Challenges

- **Keeping the model out of the maths.** The extractor could easily return a number that looks like a cost. The schema and validation layer only accept terms, and the engine computes everything.
- **Unstated terms.** Treating a missing fee or rate as zero would make most offers look cheaper than they are. Every missing term is shown as missing, and its effect is a range from assumptions.
- **Honest ranges.** Each assumed range in `data/assumptions.v1.json` shows its status and source. Of the 13 ranges, 2 are `sourced`, 9 `partly sourced` and 2 `unverified` (India cash discount and US monthly payment). Several sources go beyond the ranges used here, and the ranges have **not** been widened: India processing fees up to ₹2,000 or an uncapped 2% (range ₹0–999); India EMI bank rates from 9.75% to 25% (range 13–18%); India card EMI rates as low as 15% (card range starts at 30%); US fees up to $150 (range $0–50); US retail card APRs above 30% (card range ends at 30%). Results for offers outside a range can be wrong.
- **Engine simplifications.** Deferred interest is modelled without daily compounding, so its computed cost is likely low, and the 18% GST on interest may not apply to non-card EMIs; that is unverified.
- **Measuring extraction without real offers.** The real-offer benchmark sets are empty templates. Collecting them is a manual step described in `bench/offers/COLLECTING.md`.

## Accomplishments

- A working end-to-end path: upload or paste, extract, confirm, evaluate, with a pre-publish check on a separate page.
- Missing terms stay missing throughout the pipeline.
- Each cost figure is labelled as an assumed range, not a probability.
- The synthetic benchmark runs from the repo with saved outputs, including the places where baselines beat us.

## What we learned

- The hard part is deciding what to show when a term is absent, not computing the cost once it is known.
- On the synthetic benchmark, asking only the cash-price question did better than our picker on some one-question measures, and part of that pattern repeats on the fresh seed 20261301. The benchmark writes this down, and we report it rather than hiding it.

## Benchmark results (synthetic only)

48 synthetic cases, model extraction, seed 20261222 (`bench/results/results_model.md`). These are not real-world accuracy. The scoring is circular: ground truth is our own engine applied to hidden values, and the ad text comes from a few templates, which flatters parsers. Cost error and range width are fractions of the price. "Can't tell" counts as not correct; "wrong" is a definite verdict that is false.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0642 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1863 |
| ours | 1 | 0.0537 | 16.7% | 85.4% | 0.0% | 77.1% | 0.1344 |
| missing=0 | 0 | 0.1210 | 29.2% | - | 56.2% | - | - |
| midpoint fill | 0 | 0.0593 | 72.9% | - | 18.8% | - | - |
| always ask cash price | 1 | 0.0465 | 16.7% | 79.2% | 0.0% | 83.3% | 0.1227 |
| model asked directly | 0 | 0.1604 | 37.5% | - | 58.3% | - | - |

**The trade-off.** With no answers the app usually says "can't tell", so it is rarely correct by this count, but in this run it gave no wrong verdict. Guessing the missing values decides far more often and is also wrong more often.

**Where baselines beat us.**
- Midpoint fill has higher decision accuracy and lower cost error with 0 questions, and `missing=0` and the model asked directly also have higher decision accuracy than we do there.
- Asking only the cash-price question gives lower cost error, higher range coverage and narrower ranges than our first question. Random question order also beats our first question on cost error and range coverage.
- The regex parser has higher missing-term recall than our model extractor (100.0% vs 98.2%).

The 200-case runs with regex extraction are in `bench/results/results.md` and `bench/results/seed_20261301/results.md`. On the first of these, our accuracy when decided was 96.2%, so a definite verdict can be wrong when a true value lies outside the assumed range.

**Not measured:** extraction or decisions on real offers. The development set has 0 of 25 slots filled and the held-out set has not been read. The model extractor and the model asked directly were not run on the 200-case sets.

## What's next

- Collect real offers into the development set, following `bench/offers/COLLECTING.md`, and measure the model extractor against them.
- Widen the ranges that their sources contradict, then rerun the benchmark.
- Run the held-out set once, after the pipeline is frozen.

## Built with

Python 3.13, FastAPI, plain HTML, CSS and JavaScript, inline SVG, pytest, and a hosted LLM API configured through an environment variable (see `.env.example`).

## Venture case: pre-publish check

- **Problem this addresses.** Offer copy that omits cost terms can be published without anyone checking what the omitted terms could cost. The pre-publish check is aimed at the people who write that copy.
- **What exists today.** The `/precheck` page and `/api/precheck` endpoint, which list unstated terms, give assumed cost ranges, suggest wording, and cite RBI paragraphs for Indian offers.
- **Who would pay.** Not measured. There are no customers, pilots or interviews.
- **Market size.** Not measured. No market figures have been researched.
- **Evidence the check catches real omissions.** Not measured. It has not been tested on real offer copy.
- **Main risks.** Several assumed ranges are only partly sourced, and some sources go beyond them. The RBI rules apply only to some lenders and products, and whether they apply is for qualified counsel to decide. A business may dislike being told its copy is incomplete.
- **Next step.** Test the pre-publish check on real offer copy, with a second reviewer, and record how many unstated terms it finds and whether those findings hold up.

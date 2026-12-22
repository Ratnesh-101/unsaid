# Unsaid: what the 0% offer leaves out

## Inspiration

"0%" and "no-cost EMI" offers state a headline and leave the cost terms in the fine print. The app is built around one question: which terms does the ad not state, and how much could they cost? The judging brief for this project asks for financial honesty, so the app is designed to say "not stated" rather than fill gaps with a guess.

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
- **Tests.** pytest suites in `tests/` cover the engine, scenarios, extraction, API and benchmark code. Test result: `249 passed` (from `python -m pytest -q`).
- **Benchmark harness.** `bench/` compares the extractor, a regex parser and simple baselines on a synthetic set, and saves direct model replies under `bench/saved/direct`.

## Challenges

- **Keeping the model out of the maths.** The extractor could easily return a number that looks like a cost. The schema and validation layer only accept terms, and the engine computes everything.
- **Unstated terms.** Treating a missing fee or rate as zero would make most offers look cheaper than they are. Every missing term is shown as missing, and its effect is a range from assumptions.
- **Honest ranges.** The assumed ranges in `data/assumptions.v1.json` are all marked `unverified`, with empty source fields. We did not have sourced figures to put in them.
- **Engine simplifications.** Deferred interest is modelled without daily compounding, so its computed cost is likely low, and the 18% GST on interest may not apply to non-card EMIs; that is unverified.
- **Measuring extraction without real offers.** The real-offer benchmark sets are empty templates. Collecting them is a manual step described in `bench/offers/COLLECTING.md`.

## Accomplishments

- A working end-to-end path: upload or paste, extract, confirm, evaluate, with a pre-publish check on a separate page.
- Missing terms stay missing throughout the pipeline.
- Each cost figure is labelled as an assumed range, not a probability.
- The synthetic benchmark runs from the repo with saved outputs. Its numbers are described below.

## What we learned

- The hard part is deciding what to show when a term is absent, not computing the cost once it is known.
- On the synthetic benchmark, asking the cash-price question first did better on some measures than our multi-question picker, and the pattern repeats on the fresh seed 20261301. The benchmark writes this down, and we report it rather than hiding it.

## Benchmark results (synthetic only)

Sources: `bench/results/results.md` (200 synthetic cases, regex extraction, seed 20261222), `bench/results/results_model.md` (48 synthetic cases, model extraction, seed 20261222) and the fresh-seed run `bench/results/seed_20261301/results.md` (200 synthetic cases, regex extraction, seed 20261301). These numbers are synthetic only, not real-world accuracy: ground truth is our own engine applied to hidden values, and the ad text comes from a few templates, so these numbers flatter the parsers and say nothing about real offers. Decision accuracy with 0 questions is low because, without answers, the app reports "can't tell" rather than guess.

Cost error and range width are fractions of the price. Price and months are given to every method as the buyer's inputs, and simulated users answer questions with the true value. Decision accuracy counts "can't tell" as not correct; wrong is a definite verdict that is false. Forced-choice accuracy (grid majority) forces a decision from the simulated buyers' pay-now share whenever the engine says "can't tell"; the point baselines (`missing=0`, `midpoint fill`) and the model asked directly have no such grid. "Accuracy (all)" counts undecided cases as incorrect; "accuracy when decided" only counts the cases a method decided. "Always ask cash price" asks that one question only.

### Notes and limitations

- In-range synthetic draws copy the assumption bounds in `data/assumptions.v1.json`, so cases where every true value is in range are covered by construction (range coverage is 100.0% on those rows below).
- `bench/saved/direct` holds 152 saved replies, but `results_model.md` reports 48 cases; the remaining saved replies are not part of that report.
- Deferred interest is modelled without daily compounding (likely low).
- 18% GST on interest may not apply to non-card EMIs (unverified).

### Regex extraction, 200 cases, seed 20261222 (`results.md`)

85 of the 200 cases have at least one true value outside the generator's in-range bounds. Our model extractor was not run on this set (saved outputs for 48 of 200 cases; it needs a key and `--model`), so the rows below use the regex parser's extraction and compare missing-term handling and question choice only. The model asked directly was not run here either.

- Extraction (regex parser): field F1 0.941; missing-term recall 100.0%.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0574 | 1.0% | 64.5% | 0.0% | 91.5% | 0.2122 |
| ours | 1 | 0.0450 | 17.5% | 79.0% | 0.0% | 90.0% | 0.1661 |
| missing=0 | 0 | 0.1121 | 42.5% | - | 43.5% | - | - |
| midpoint fill | 0 | 0.0607 | 66.0% | - | 28.5% | - | - |
| always ask cash price | 0 | 0.0574 | 1.0% | 64.5% | 0.0% | 91.5% | 0.2122 |
| always ask cash price | 1 | 0.0455 | 9.0% | 70.5% | 0.0% | 89.5% | 0.1492 |
| random question order | 0 | 0.0574 | 1.0% | 64.5% | 0.0% | 91.5% | 0.2122 |
| random question order | 1 | 0.0533 | 7.5% | 69.5% | 0.0% | 87.5% | 0.1732 |
| model asked directly | 0 | not run | not run | not run | not run | not run | not run |

Questions needed for a definite verdict (extraction: regex parser):

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 66.5% | 2.27 | 64.0% | 96.2% |
| always ask cash price | 9.0% | 0.89 | 9.0% | 100.0% |
| random question order | 63.5% | 2.89 | 61.0% | 96.1% |

Our ranges by whether the case has an out-of-range true value:

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 115 | 100.0% | 0.2196 |
| some value outside | 85 | 80.0% | 0.2023 |

Where a baseline beats us (averages):

- missing=0 beats us on decision accuracy, 0 questions: 0.4250 vs 0.0100.
- midpoint fill beats us on decision accuracy, 0 questions: 0.6600 vs 0.0100.
- always ask cash price beats us on range width / price, 1 question: 0.1492 vs 0.1661.

### Model extraction, 48 cases, seed 20261222 (`results_model.md`)

Run with `.venv\Scripts\python -m bench.run --model --n 48` (Windows) or `.venv/bin/python -m bench.run --model --n 48` (macOS/Linux). 25 of the 48 cases have at least one true value outside the generator's in-range bounds. Model extraction ran through the hosted LLM API configured through an environment variable; 0 of 48 calls failed, and failures count as nothing extracted. The model asked directly answered 48 of 48, and unanswered cases count as not correct.

- Extraction: ours field F1 0.971, missing-term recall 98.2%; regex parser field F1 0.940, missing-term recall 100.0%; model asked directly field F1 0.951, missing-term recall 87.4%.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0619 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1813 |
| ours | 1 | 0.0515 | 16.7% | 85.4% | 0.0% | 77.1% | 0.1295 |
| missing=0 | 0 | 0.1162 | 31.2% | - | 54.2% | - | - |
| midpoint fill | 0 | 0.0587 | 72.9% | - | 18.8% | - | - |
| always ask cash price | 0 | 0.0619 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1813 |
| always ask cash price | 1 | 0.0442 | 16.7% | 79.2% | 0.0% | 83.3% | 0.1177 |
| random question order | 0 | 0.0619 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1813 |
| random question order | 1 | 0.0516 | 10.4% | 79.2% | 0.0% | 79.2% | 0.1383 |
| model asked directly | 0 | 0.1604 | 37.5% | - | 58.3% | - | - |

Questions needed for a definite verdict (extraction: model):

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 72.9% | 2.14 | 72.9% | 100.0% |
| always ask cash price | 16.7% | 0.75 | 16.7% | 100.0% |
| random question order | 72.9% | 2.66 | 72.9% | 100.0% |

Our ranges by whether the case has an out-of-range true value:

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 23 | 100.0% | 0.1988 |
| some value outside | 25 | 68.0% | 0.1652 |

Where a baseline beats us (averages):

- regex parser beats us on missing-term recall: 1.0000 vs 0.9820.
- missing=0 beats us on decision accuracy, 0 questions: 0.3125 vs 0.0417.
- midpoint fill beats us on cost error / price, 0 questions: 0.0587 vs 0.0619.
- midpoint fill beats us on decision accuracy, 0 questions: 0.7292 vs 0.0417.
- always ask cash price beats us on cost error / price, 1 question: 0.0442 vs 0.0515.
- always ask cash price beats us on range coverage, 1 question: 0.8333 vs 0.7708.
- always ask cash price beats us on range width / price, 1 question: 0.1177 vs 0.1295.
- random question order beats us on range coverage, 1 question: 0.7917 vs 0.7708.
- model asked directly beats us on decision accuracy: 0.3750 vs 0.0417.

### Fresh seed 20261301, 200 cases, regex extraction (`seed_20261301/results.md`)

74 of the 200 cases have at least one true value outside the generator's in-range bounds. The model extractor and the model asked directly were not run on this seed, so the rows below use the regex parser's extraction.

- Extraction (regex parser): field F1 0.951; missing-term recall 100.0%.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0589 | 0.5% | 66.0% | 0.0% | 95.5% | 0.2228 |
| ours | 1 | 0.0433 | 15.5% | 76.5% | 0.0% | 95.0% | 0.1658 |
| missing=0 | 0 | 0.1170 | 41.0% | - | 47.0% | - | - |
| midpoint fill | 0 | 0.0608 | 55.5% | - | 37.5% | - | - |
| always ask cash price | 0 | 0.0589 | 0.5% | 66.0% | 0.0% | 95.5% | 0.2228 |
| always ask cash price | 1 | 0.0473 | 6.5% | 71.5% | 0.0% | 96.0% | 0.1565 |
| random question order | 0 | 0.0589 | 0.5% | 66.0% | 0.0% | 95.5% | 0.2228 |
| random question order | 1 | 0.0495 | 9.5% | 73.0% | 0.0% | 93.5% | 0.1691 |
| model asked directly | 0 | not run | not run | not run | not run | not run | not run |

Questions needed for a definite verdict (extraction: regex parser):

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 68.5% | 2.21 | 68.5% | 100.0% |
| always ask cash price | 6.5% | 0.92 | 6.5% | 100.0% |
| random question order | 65.0% | 2.69 | 65.0% | 100.0% |

Our ranges by whether the case has an out-of-range true value:

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 126 | 100.0% | 0.2060 |
| some value outside | 74 | 87.8% | 0.2513 |

Where a baseline beats us (averages):

- missing=0 beats us on decision accuracy, 0 questions: 0.4100 vs 0.0050.
- midpoint fill beats us on decision accuracy, 0 questions: 0.5550 vs 0.0050.
- always ask cash price beats us on range coverage, 1 question: 0.9600 vs 0.9500.
- always ask cash price beats us on range width / price, 1 question: 0.1565 vs 0.1658.

Real offers (development and held-out): [RESULT: not run. The templates are empty — 0 of 25 development slots filled, and the held-out set has not been read.]

## What's next

- Collect real offers into the development set, following `bench/offers/COLLECTING.md`, and measure the model extractor against them.
- Source the assumed ranges and replace the `unverified` status with citations.
- Run the held-out set once, after the pipeline is frozen.

## Built with

Python 3.13, FastAPI, plain HTML, CSS and JavaScript, inline SVG, pytest, and a hosted LLM API configured through an environment variable (see `.env.example`).

## Venture case: pre-publish check

- **Problem this addresses.** Offer copy that omits cost terms can be published without anyone checking what the omitted terms could cost. The pre-publish check is aimed at the people who write that copy.
- **What exists today.** The `/precheck` page and `/api/precheck` endpoint, which list unstated terms, give assumed cost ranges, suggest wording, and cite RBI paragraphs for Indian offers.
- **Who would pay.** [RESULT: not measured. No customers, pilots or interviews exist yet.]
- **Market size.** [RESULT: not measured. No market figures have been researched or verified.]
- **Evidence the check catches real omissions.** [RESULT: not measured on real offer copy.]
- **Main risks.** The ranges are unverified assumptions. The RBI rules apply only to some lenders and products, and whether they apply is for qualified counsel to decide. A business may dislike being told its copy is incomplete.
- **Next step.** Test the pre-publish check on real offer copy, with a second reviewer, and record how many unstated terms it finds and whether those findings hold up.

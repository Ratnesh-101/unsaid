# Unsaid: what the 0% offer leaves out

## Inspiration

"0%" and "no-cost EMI" offers state a headline and leave the cost terms in the fine print. The app is built around one question: which terms does the ad not state, and how much could they cost? The judging brief for this project asks for financial honesty, so the app is designed to say "not stated" rather than fill gaps with a guess.

## What it does

- **Reads an offer.** You paste ad text, or upload a PNG, JPEG or WebP image of an offer (up to 5 MB). Sample offers (`us-deferred`, `in-nocost`, `disclosed-cheap`) work without any key.
- **Extracts terms.** For each cost term (price, plan length, fee, interest rate or APR, deferred or waived interest, monthly payment, cash discount) the extractor reports `stated`, `missing` or `ambiguous`, with the snippet it came from. A missing term is never treated as zero.
- **Shows the blanks.** The fine print view lists the terms the ad does not state, with blank-filled wording you could check against a lender's terms.
- **Asks one question.** The picker chooses the unknown term whose answer would most reduce the spread of outcomes, and asks about that one.
- **Says when paying now is cheaper.** It compares the plan's present value with the cash price for each combination of assumed values, and reports a verdict: pay now, the plan, the same, or "can't tell" when the scenarios disagree.
- **Pre-publish check.** `/precheck` takes offer copy from a business, lists the cost terms it does not state, gives an assumed cost range for each, and suggests wording with blanks. For Indian offers it cites two RBI documents with paragraph numbers and scope notes. It is not legal advice and says so on the page.

## How we built it

- **Plain Python does all the maths.** `app/engine.py` holds the schedules (an Indian EMI schedule with GST on interest and the fee, and a US deferred-interest schedule), present value, break-even discount and nominal APR. The extractor (`app/extract.py`) only reports terms and never calculates costs.
- **Scenario grid.** `app/scenarios.py` enumerates evenly spaced values for each unknown term, using the ranges in `data/assumptions.v1.json`, and weights every combination equally. The output is labelled as weighting, not probability.
- **Validation.** Model output is checked against a schema, snippets must appear in the pasted text, out-of-range values are dropped, and a discount at or above the price is marked ambiguous.
- **Web layer.** FastAPI in `app/main.py`, with plain HTML, CSS, JavaScript and inline SVG in `static/`. No frontend framework and no database.
- **Tests.** pytest suites in `tests/` cover the engine, scenarios, extraction, API and benchmark code. Test result: `232 passed` (from `python -m pytest -q`).
- **Benchmark harness.** `bench/` compares the extractor, a regex parser and simple baselines on a synthetic set.

## Challenges

- **Keeping the model out of the maths.** The extractor could easily return a number that looks like a cost. The schema and validation layer only accept terms, and the engine computes everything.
- **Unstated terms.** Treating a missing fee or rate as zero would make most offers look cheaper than they are. Every missing term is shown as missing, and its effect is a range from assumptions.
- **Honest ranges.** The assumed ranges in `data/assumptions.v1.json` are all marked `unverified`, with empty source fields. We did not have sourced figures to put in them.
- **Measuring extraction without real offers.** The real-offer benchmark sets are empty templates. Collecting them is a manual step described in `bench/offers/COLLECTING.md`.

## Accomplishments

- A working end-to-end path: upload or paste, extract, confirm, evaluate, with a pre-publish check on a separate page.
- Missing terms stay missing throughout the pipeline.
- Each cost figure is labelled as an assumed range, not a probability.
- The synthetic benchmark runs from the repo with saved outputs. Its numbers are described below.

## What we learned

- The hard part is deciding what to show when a term is absent, not computing the cost once it is known.
- On the synthetic benchmark, asking the cash-price question first did better on some measures than our multi-question picker. The benchmark writes this down, and we report it rather than hiding it.

## Benchmark results (synthetic only)

Sources: `bench/results/results.md` (200 synthetic cases, regex extraction) and `bench/results/results_model.md` (48 synthetic cases, model extraction), both with seed 20261222. These numbers are synthetic only, not real-world accuracy: ground truth is our own engine applied to hidden values, and the ad text comes from a few templates, so these numbers flatter the parsers and say nothing about real offers. Decision accuracy with 0 questions is low because, without answers, the app reports "can't tell" rather than guess.

### Regex extraction, 200 cases (`results.md`)

90 of the 200 cases have at least one true value outside the generator's in-range bounds.

- Extraction (regex parser): field F1 0.941; missing-term recall 100.0%.
- Estimates and decisions (extraction: regex parser):
  - Our picker with 0 questions: cost error 0.0574 of price; decision accuracy 1.0%; wrong-decision rate 0.0%; range coverage 91.5%; range width 0.2122.
  - Our picker with 1 question: cost error 0.0455 of price; decision accuracy 17.5%; wrong-decision rate 0.0%; range coverage 90.0%; range width 0.1680.
  - Our picker decides 72.0% of cases, with a mean of 2.28 questions when decided, at 69.5% accuracy once stopped.

Where a baseline beats us (averages):

- missing=0 beats us on decision accuracy, 0 questions: 0.4800 vs 0.0100.
- midpoint fill beats us on decision accuracy, 0 questions: 0.6900 vs 0.0100.
- always ask cash price beats us on range width / price, 1 question: 0.1492 vs 0.1680.

### Model extraction, 48 cases (`results_model.md`)

26 of the 48 cases have at least one true value outside the generator's in-range bounds. Model extraction ran on the Gemini API with `gemini-3.5-flash-lite`; 0 of 48 calls failed. The model-asked-directly baseline answered 48 of 48.

- Extraction: ours field F1 0.980, missing-term recall 96.4%; regex parser field F1 0.940, missing-term recall 100.0%; model asked directly field F1 0.951, missing-term recall 87.4%.
- Estimates and decisions (extraction: model):
  - Our picker with 0 questions: cost error 0.0534 of price; decision accuracy 4.2%; wrong-decision rate 0.0%; range coverage 79.2%; range width 0.1332.
  - Our picker with 1 question: cost error 0.0449 of price; decision accuracy 18.8%; wrong-decision rate 0.0%; range coverage 72.9%; range width 0.0888.
  - Our picker decides 77.1% of cases, with a mean of 2.00 questions when decided, at 77.1% accuracy once stopped.
  - Model asked directly (0 questions): cost error 0.1604 of price; decision accuracy 37.5%; wrong-decision rate 58.3%.

Where a baseline beats us (averages):

- regex parser beats us on missing-term recall: 1.0000 vs 0.9640.
- missing=0 beats us on decision accuracy, 0 questions: 0.3542 vs 0.0417.
- midpoint fill beats us on cost error / price, 0 questions: 0.0456 vs 0.0534.
- midpoint fill beats us on decision accuracy, 0 questions: 0.7500 vs 0.0417.
- always ask cash price beats us on cost error / price, 1 question: 0.0347 vs 0.0449.
- always ask cash price beats us on range coverage, 1 question: 0.7917 vs 0.7292.
- always ask cash price beats us on range width / price, 1 question: 0.0697 vs 0.0888.
- random question order beats us on range coverage, 1 question: 0.7500 vs 0.7292.
- model asked directly beats us on decision accuracy: 0.3750 vs 0.0417.

Real offers (development and held-out): [RESULT: not run. The templates are empty — 0 of 25 development slots filled, and the held-out set has not been read.]

## What's next

- Collect real offers into the development set, following `bench/offers/COLLECTING.md`, and measure the model extractor against them.
- Source the assumed ranges and replace the `unverified` status with citations.
- Run the held-out set once, after the pipeline is frozen.
- Make the picker's stopping rule match the baseline results above, or report why it does not.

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

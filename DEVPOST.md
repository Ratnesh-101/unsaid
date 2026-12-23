# Unsaid: what the 0% offer leaves out

**Tagline:** See what a 0% or no-cost EMI ad doesn't say, and when paying now is cheaper.

**Code:** https://github.com/Ratnesh-101/unsaid · **Walkthrough video:** `docs/demo.webm` in the repo · Runs without an API key on the three sample offers and, with a simple pattern reader, on pasted text.

## Problem and intended users

A shopper choosing between paying now and a "0%" plan is rarely shown the fee, the lender's rate, the tax on interest, the discount they give up, or what happens if a balance is left. The intended user is that shopper, on a phone, in India or the US. A second view serves the compliance or product lead who approves offer copy at a checkout or pay-later provider.

## Data sources

- Assumption ranges in `data/assumptions.v1.json`, each with a source link, access date and status (some are only partly sourced or unverified).
- Three Reserve Bank of India pages, cited with paragraph numbers and scope notes, for Indian offers in the pre-publish check.
- Fictional sample offers and a seeded synthetic stress set. No real offers have been hand-checked yet and no personal data is used.

## AI methods and key design choices

- A hosted vision-language model (Google Gemini, `gemini-3.5-flash-lite`) only reads terms. It never calculates.
- Every stated value must appear in the quoted snippet, and for pasted text the snippet must appear in the ad (a screenshot has no text to check against); conditional-interest wording anywhere in the ad blocks "waived"; unsure means ambiguous.
- All money maths is plain Python. The question picker works over an equal-weight grid of the unknowns, and says so.
- The app says "can't tell" when the scenarios disagree, and never says what you should do.

AI tools were also used to help write the code and text of this project.

## Inspiration

"0%" and "no-cost EMI" offers state a headline and leave the cost terms in the fine print. The app is built around one question: which terms does the ad not state, and how much could they cost? The app says "not stated" rather than fill a gap with a guess.

## What it does

- **Reads an offer.** You paste ad text, or upload a PNG, JPEG or WebP image of an offer (up to 5 MB). Sample offers (`us-deferred`, `in-nocost`, `disclosed-cheap`) work without any key.
- **Extracts terms.** For each cost term (price, plan length, fee, interest rate or APR, deferred or waived interest, monthly payment, cash discount) the extractor reports `stated`, `missing` or `ambiguous`, with the snippet it came from. A missing term is never treated as zero.
- **Shows the blanks.** The fine print view lists the terms the ad does not state, with blank-filled wording you could check against a lender's terms.
- **Asks one question.** The picker targets decision error first: it chooses the unknown term whose answer most reduces expected decision error, `min(p, 1 - p)`, across the scenario grid, breaking ties by extra-cost range narrowing, and asks about that one.
- **Says when paying now is cheaper.** It compares the plan's present value with the cash price for each combination of assumed values, and reports a verdict: pay now, the plan, the same, or "can't tell" when the scenarios disagree.
- **Pre-publish check.** `/precheck` takes offer copy from a business, lists the cost terms it does not state, gives an assumed cost range for each, and suggests wording with blanks. For Indian offers it cites three RBI documents with paragraph numbers and scope notes. It is not legal advice and says so on the page.

## How we built it

- **Plain Python does all the maths.** `app/engine.py` holds the schedules (an Indian EMI schedule with GST on interest and the fee, and a US deferred-interest schedule), present value, break-even discount and nominal APR. The extractor (`app/extract.py`) only reports terms and never calculates costs.
- **Scenario grid.** `app/scenarios.py` enumerates evenly spaced values for each unknown term, using the ranges in `data/assumptions.v1.json`, and weights every combination equally. The output is labelled as weighting, not probability.
- **Validation.** Model output is checked against a schema, snippets must appear in the pasted text, out-of-range values are dropped, and a discount at or above the price is marked ambiguous.
- **Web layer.** FastAPI in `app/main.py`, with plain HTML, CSS, JavaScript and inline SVG in `static/`. No frontend framework and no database.
- **Tests.** pytest suites in `tests/` cover the engine, scenarios, extraction, API and benchmark code. Test result: `412 passed` on Linux, including the browser tests. GitHub Actions runs the other tests and the offline benchmark on Linux, macOS and Windows. Without a model key, pasted text is read by a simple pattern reader. It is not the regex parser scored below and its accuracy has not been measured; check every value.
- **Benchmark harness.** `bench/` compares the extractor, a regex parser and simple baselines on a synthetic set, and saves direct model replies under `bench/saved/direct`.

## Challenges

- **Keeping the model out of the maths.** The extractor could easily return a number that looks like a cost. The schema and validation layer only accept terms, and the engine computes everything.
- **Unstated terms.** Treating a missing fee or rate as zero would make most offers look cheaper than they are. Every missing term is shown as missing, and its effect is a range from assumptions.
- **Honest ranges.** Each assumed range in `data/assumptions.v1.json` shows its status and source. Of the 13 ranges, 5 are `sourced`, 6 `partly sourced` and 2 `unverified` (India cash discount and US monthly payment). Ranges still do not cover everything: some lenders charge an uncapped percentage fee, and most sources describe only one lender or program.
- **Engine simplifications.** Deferred interest is modelled without daily compounding, so its computed cost is likely low, and the 18% GST on interest may not apply to non-card EMIs; that is unverified.
- **Measuring extraction without real offers.** The real-offer benchmark sets are empty templates. Collecting them is a manual step described in `bench/offers/COLLECTING.md`.

## Accomplishments

- A working end-to-end path: upload or paste, extract, confirm, evaluate, with a pre-publish check on a separate page.
- Missing terms stay missing throughout the pipeline.
- Each cost figure is labelled as an assumed range, not a probability.
- The synthetic benchmark runs from the repo with saved outputs, including the places where baselines beat us.

## What we learned

- The hard part is deciding what to show when a term is absent, not computing the cost once it is known.
- On the synthetic benchmark, simple baselines beat us on some measures: guessing the missing values gives a definite answer far more often before any question, and asking only the cash-price question gives slightly higher range coverage after one question. We report this rather than hiding it.

## Benchmark results (synthetic only)

72 synthetic cases, model extraction, seed 20261222 (`bench/results/results_model.md`). These are not real-world accuracy. The scoring is circular: ground truth is our own engine applied to hidden values, and the ad text comes from a few templates, which flatters parsers. Cost error and range width are fractions of the price. "Can't tell" counts as not correct; "wrong" is a definite verdict that is false.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0614 | 2.8% | 65.3% | 0.0% | 90.3% | 0.2424 |
| ours | 1 | 0.0484 | 18.1% | 87.5% | 0.0% | 94.4% | 0.1711 |
| missing=0 | 0 | 0.1271 | 36.1% | - | 52.8% | - | - |
| midpoint fill | 0 | 0.0670 | 66.7% | - | 23.6% | - | - |
| always ask cash price | 1 | 0.0482 | 13.9% | 68.1% | 0.0% | 98.6% | 0.1792 |
| model asked directly | 0 | 0.1530 | 31.9% | - | 65.3% | - | - |

**The trade-off.** With no answers the app usually says "can't tell", so it is rarely correct by this count, but in this run it gave no wrong verdict. Guessing the missing values decides far more often and is also wrong more often.

**Where baselines beat us.**
- Midpoint fill, `missing=0` and the model asked directly have higher decision accuracy than we do with 0 questions, because they usually give a definite answer.
- After one question, asking only the cash price gives higher range coverage (98.6% vs 94.4%) and very slightly lower cost error (0.0482 vs 0.0484) than our first question.
- The regex parser has higher missing-term recall than our model extractor (100.0% vs 98.3%).

The 200-case runs with regex extraction are in `bench/results/results.md` and `bench/results/seed_20261301/results.md`. On the first of these, our accuracy when decided was 96.3%, so a definite verdict can be wrong when a true value lies outside the assumed range.

**Stricter checks** (`python -m bench.checks`, details in the README).
- If a midpoint guess gets the answer to our question too, our lead over it is within noise. Always asking what the buyer would do with the money also does about as well as our question picker. What the grid adds is a range and the option to say "can't tell".
- After all useful questions, the app gave a definite verdict in 229 of 400 synthetic cases (two seeds, regex extraction), and 4 of those were false.
- "Model asked directly" got no assumption ranges and no follow-up question, so its wrong rate is not a fair measure of that model.

**Not measured:** extraction or decisions on real offers. The development set has 0 of 25 slots filled and the held-out set has not been read. The model extractor and the model asked directly were not run on the 200-case sets.

## Limitations and risks

- **It can be wrong.** A definite verdict can be false when a true value lies outside the assumed range. Only 5 of the 13 ranges are fully sourced, each from one lender or program.
- **It can misread an offer,** especially a screenshot, or without a model key. The user confirms every term before any result.
- **The schedules are simplified.** Late payments, penalty rates and early closure are not modelled, and US deferred interest is likely understated.
- **Privacy.** With a model key set, pasted text and images go to Google's Gemini API. Unpublished offer copy should not be pasted there without permission.
- **What to verify before acting:** the pay-today price, the fee and its tax, the lender's rate, whether interest is deferred or waived, and the lender's full terms.

This is education, not financial or legal advice.

## What's next

- Collect real offers into the development set, following `bench/offers/COLLECTING.md`, and measure the model extractor against them.
- Source the remaining ranges from more than one lender.
- Run the held-out set once, after the pipeline is frozen.

## Built with

Python 3.13, FastAPI, plain HTML, CSS and JavaScript, inline SVG, pytest, and a hosted LLM API configured through an environment variable (see `.env.example`).

## Attribution

FastAPI, Uvicorn, python-multipart, HTTPX, pytest and Playwright (versions in `requirements.txt`, except Playwright); Google Gemini API; three Reserve Bank of India pages; lender and regulator pages linked in `data/assumptions.v1.json`. Sample offers and brands are invented. Licence: MIT.

## Venture case: pre-publish check

**What the check returns** for the fictional India sample ("No-cost EMI for 6 months", ₹60,000). This is real output of the code on an invented ad, not evidence about real offers.

| Missing term | Possible effect (assumed ranges) | Wording to complete |
|---|---|---|
| Processing or plan fee | ₹0 to ₹2,360 with GST | Processing fee: ₹____ plus GST ₹____. |
| Lender's annual interest rate | ₹301 to ₹746 with GST | The lender charges interest at ____% a year; total interest ₹____ plus GST ₹____. |
| Discount given up by taking the plan | ₹0 to ₹6,000 | Price if paid in full today: ₹____. Price on EMI: ₹____. |

The rule citations are for India only; US offers get none.

- **Who would pay (a hypothesis, untested).** A compliance or product lead at a checkout or pay-later provider who has to approve offer copy. It would be refuted if such people already catch these omissions in review, or will not paste drafts into an outside tool.

- **Problem this addresses.** Offer copy that omits cost terms can be published without anyone checking what the omitted terms could cost. The pre-publish check is aimed at the people who write that copy.
- **What exists today.** The `/precheck` page and `/api/precheck` endpoint, which list unstated terms, give assumed cost ranges, suggest wording, and cite RBI paragraphs for Indian offers.
- **Evidence of demand.** Not measured. There are no customers, pilots or interviews.
- **Market size.** Not measured. No market figures have been researched.
- **Evidence the check catches real omissions.** Not measured. It has not been tested on real offer copy.
- **Main risks.** Several assumed ranges rest on one lender or are only partly sourced. The RBI rules apply only to some lenders and products, and whether they apply is for qualified counsel to decide. A business may dislike being told its copy is incomplete.
- **Next step.** Test the pre-publish check on real offer copy, with a second reviewer, and record how many unstated terms it finds and whether those findings hold up.

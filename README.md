# Unsaid

Unsaid reads a "0%" or "no-cost EMI" offer, shows which cost terms the ad leaves out, asks the one question most likely to change the answer, and says when paying now costs less.

This is education, not financial or legal advice.

## Screenshots

All offers shown are fictional.

| The offer and its blanks | The answer and the next question | Pasted text read by the model |
|---|---|---|
| <img src="docs/screenshots/1-offer.png" width="240" alt="A fictional sofa ad with a confirm button"> | <img src="docs/screenshots/2-result.png" width="240" alt="Can't tell yet, with cost bars and one question"> | <img src="docs/screenshots/3-pasted-text-read.png" width="240" alt="Terms read from pasted text, for the user to confirm"> |

A [recorded walkthrough](docs/demo.webm) of the sample flow can be remade with `python docs/make_demo.py`. Browser tests are in `tests/e2e`; install `requirements-dev.txt` to run them (they are skipped if Playwright, or both Edge and Playwright's Chromium, are missing).

## Problem

An offer can say "0%" or "no-cost" and still leave out terms that decide what it costs: a processing fee, the bank's interest rate behind the EMI, a discount given up, or interest charged back to the purchase date. A missing term is not a zero. Unsaid keeps it blank, shows the range of outcomes under stated assumptions, and lets you narrow it.

## Who it is for

- A buyer looking at an instalment offer in India or the US.
- The buyer for the second view: the compliance or product lead who approves offer copy at a pay-later or checkout provider (the `/precheck` page).

These are intended users. No user study has been run.

## Setup

You need Python 3.13 and an internet connection to install packages. **No API key is needed** to run the app with the sample offers.

From the root of a fresh clone, paste one line.

Windows PowerShell:

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -r requirements.txt; .venv\Scripts\python -m uvicorn app.main:app
```

macOS / Linux:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && .venv/bin/python -m uvicorn app.main:app
```

Then open <http://127.0.0.1:8000>. The Windows line was tested on a copy of the project on Windows 11 with Python 3.13. GitHub Actions installs the requirements and runs the tests and the offline benchmark on Linux, macOS and Windows (browser tests skipped there). The macOS / Linux line was tested on a fresh copy on Linux with Python 3.13; it has not been tried on a Mac.

Tests: `412 passed` on Linux with `requirements-dev.txt` and Playwright's Chromium. The browser tests use Edge, or Chromium if Edge is missing, and are skipped when neither is installed.

```powershell
.venv\Scripts\python -m pytest -q
```

On macOS / Linux use `.venv/bin/python -m pytest -q`.

### What works without a key

| Works without a key | Needs `GEMINI_API_KEY` |
|---|---|
| The three sample offers (fictional ads with saved terms) | Reading pasted text with the model |
| Correcting terms, answering questions, editing assumptions | Reading your own screenshot (PNG, JPEG or WebP, up to 5 MB) |
| Precheck on a sample offer | Precheck on your own copy with the model |
| Pasted text and precheck, read by a simple pattern reader that marks anything unsure as ambiguous | |

Without a key the pattern reader (`app/regex_reader.py`) reads only plain wording. It is not the regex parser scored in the benchmark, and its accuracy has not been measured. It can miss a term or misread an unusual ad, so check every value it fills in.

### Environment variables

| Name | Needed | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Only for your own text or images | Key for the Gemini API |
| `UNSAID_MODEL` | No | Model name. Default: `gemini-3.5-flash-lite` |

The app reads real environment variables. It does not load `.env` files; `.env.example` only lists the names. Set a variable in the same shell before starting the server:

```powershell
$env:GEMINI_API_KEY = "your-key"
```

```bash
export GEMINI_API_KEY="your-key"
```

## Architecture

The model only extracts terms. All arithmetic is plain Python.

```mermaid
flowchart LR
  A["Offer text or screenshot"] -->|needs key| X["extract.py + vision.py<br/>(Gemini: terms only)"]
  A -->|pasted text, no key| R["regex_reader.py"]
  R --> C
  R --> P
  S["Saved sample offers"] --> C
  X --> C["User checks and corrects terms"]
  C --> E["scenarios.py<br/>grid + question picker"]
  J["assumptions.v1.json"] --> E
  E <--> M["engine.py<br/>cash-flow maths"]
  E --> U["Result page (HTML, CSS, JS, SVG)"]
  X --> P["precheck.py<br/>unstated-term report"]
  S --> P
  P <--> E
```

| Path | Contents |
|---|---|
| `app/main.py` | FastAPI routes and upload limits |
| `app/vision.py` | The only call to a model provider |
| `app/regex_reader.py` | Pattern reader for pasted text when there is no key |
| `app/extract.py` | Prompt, schema and validation of extracted terms |
| `app/engine.py` | Schedules, present value, break-even, APR |
| `app/scenarios.py` | Scenario grid, verdict, question picker |
| `app/assumptions.py` | Loads and validates assumption ranges and your edits |
| `app/precheck.py` | Report on unstated terms, suggested wording, references |
| `static/` | Front end with no framework |
| `bench/` | Benchmark, baselines and collection templates |
| `tests/` | pytest suite |

There is no database and no account system.

Each extracted term is marked `stated`, `missing` or `ambiguous`. For pasted text, a term counts as stated only if the model's quoted snippet appears word for word in the ad. That check shows the words are in the ad, not that they describe that term. For a screenshot there is no text to match against. Check the values yourself in both cases.

Privacy: when a model key is set, your own offer's text or image is sent to Google's Gemini API (the request sets `store: false`). Without a key, pasted text is read on the server by a pattern reader and is not sent to Google. Uploads are not stored.

## Data sources

### Assumption ranges

The ranges in [`data/assumptions.v1.json`](data/assumptions.v1.json) carry a status, source link, access date and note. Of the 13 ranges, 5 are `sourced`, 6 `partly sourced` and 2 `unverified` (India cash discount and US monthly payment). Ranges still do not cover everything: some lenders charge an uncapped percentage fee, and most sources describe only one lender or program. The ranges were widened on 23 December 2026 to match those sources. They are assumptions, not probabilities, and you can edit them in the app.

| Term | India | US |
|---|---|---|
| Fee | ₹0 to ₹2,000 | $0 to $150 |
| Bank rate behind the EMI, per year | 9.75% to 25% | not used |
| APR behind the promotion | not used | 20% to 36% |
| Monthly payment | the stated instalment, if any | 1% of price up to the payment that clears the balance in time |
| Discount given up | 0% to 10% of price | 0% to 5% of price |
| Return on savings, per year | 3% to 7% | 0% to 4.5% |
| Cost of borrowing, per year | 8.75% to 24% | 8% to 36% |
| Card balance rate, per year | 15% to 45% | 20% to 36% |

The India calculation also applies 18% GST to interest and to the processing fee. This is a constant in `app/engine.py`; verify it for your case. Whether the 18% GST on interest applies to non-card EMIs is unverified.

The lower end of the US monthly payment range is capped at half the clearing payment, unless you edit it.

### Reserve Bank of India pages

These appear only in the precheck report for Indian offers. The first and third were recorded as accessed on 2026-12-22, the second on 2026-12-24.

| Page | What it is cited for | Scope and limits |
|---|---|---|
| [Key Facts Statement (KFS) for Loans & Advances, RBI/2024-25/18, April 15, 2024](https://rbi.org.in/scripts/NotificationUser.aspx?Id=12663&Mode=0) | Paras 6 and 8: APR includes all charges; charges not in the KFS cannot be levied without explicit consent | Retail and MSME term loans of the regulated entities it addresses, new loans sanctioned on or after October 1, 2024. Credit card receivables are exempt. It governs a pre-contract statement to borrowers, not advertising. Not checked: whether later Directions replaced or consolidated it |
| [RBI (Commercial Banks - Credit Cards and Debit Cards: Issuance and Conduct) Directions, 2025, RBI/DOR/2025-26/155](https://rbi.org.in/SCRIPTS/BS_ViewMasDirections.aspx?id=13155) | Para 12(3): EMI conversion with an interest component is not to be camouflaged as zero-interest or no-cost EMI | Credit cards issued by commercial banks, not by small finance, payments or local area banks. It does not cover other pay-later or term-loan offers |
| [RBI (Non-Banking Financial Companies - Credit Cards: Issuance and Conduct) Directions, 2025](https://rbi.org.in/SCRIPts/BS_ViewMasDirections.aspx?id=12956) | Para 13(3): EMI conversion with an interest component is not to be camouflaged as zero-interest or no-cost EMI | Credit cards issued by the NBFCs listed in para 3 (including HFCs), **not by banks**. It does not cover other pay-later or term-loan offers |

No US legal references are given. The report does not decide whether any ad complies with any rule.

## Method

Symbols: `P` price, `N` months, `F` fee, `R` bank rate, `D` discount given up by not paying now, `a` yearly rate on the money if you keep it, `O_m` payment in month `m`.

### India (no-cost EMI)

The model assumes the advertised EMI is `E = P / N`, that the bank charges interest inside that EMI (so the amount lent is smaller than `P`), and that GST falls on the interest and fee on top.

```text
r          = R / 12
B_1        = E * (1 - (1 + r)^-N) / r          (B_1 = P when r = 0)
interest_m = B_m * r
B_(m+1)    = B_m - (E - interest_m)
O_m        = E + 0.18 * interest_m             (+ 1.18 * F in month 1)
```

The cash discount is a separate gap: money taken off only if you pay in full today. It does not change the amount lent or the instalment; it is compared against the plan's present value. A discount you get either way should be left out of it (or entered as 0).

If the stated instalments total more than the price (by more than ₹1 a month), the offer is treated as interest-bearing: the instalments are the cash flows and GST on the interest is added from the bank rate.

### US (deferred or waived interest)

- **Deferred:** each month `balance * APR / 12` is tracked on the unpaid balance. You pay the monthly payment. If a balance remains after month `N`, the model assumes you pay it then, together with all the tracked interest. If the balance is cleared, no interest is charged. Interest is tracked monthly without daily compounding, so the modelled deferred interest is likely low.
- **Waived:** `N` equal payments of `P / N`, no interest.
- A fee is added to the first payment.

For deferred interest, a shortfall of up to $0.01 a month is treated as paid off with the last payment (card statements round instalments).

### Comparison

```text
PV          = sum of O_m / (1 + a/12)^m
advantage   = PV - (P - D)                     (positive: paying now costs less)
extra cost  = sum of O_m - P + D               (undiscounted)
break-even  = P - PV                           (discount at which both cost the same)
nominal APR = 12 * i, where sum of O_m / (1 + i)^m = P - D
```

### Grid and weighting

- Each unstated money or rate term takes 5 evenly spaced values across its range (one value if the range is a single point). An unstated US monthly payment also takes a sixth value, just short of clearing the balance.
- Unstated interest type takes both `deferred` and `waived`.
- The alternative use of money is savings, borrowing or a card balance, each at 3 evenly spaced rates. If you give your own rate, only that rate is used.
- Every combination is weighted equally. **The shares are not probabilities.**

The verdict is `pay_now` when paying now is cheaper in at least one combination and dearer in none, `plan` for the reverse, `same` when they tie everywhere, and `cant_tell` when combinations disagree. A difference of 0.005 currency units or less counts as a tie.

### Question picker

For each unknown term, let `p` be the share of combinations where paying now is cheaper, and `error = min(p, 1 - p)`. The picker splits the grid by that term's values and measures how much the average error falls. The term with the largest fall is asked. Ties go to the larger narrowing of the extra-cost range, then to a fixed term order. No question is asked once the verdict is settled and no answer would narrow the cost range by at least 1 currency unit.

## Evaluation

The benchmark is in `bench/`. It compares our method with simple baselines (a regex parser, treating missing as zero, midpoint fill, other question orders, and asking the model directly).

```powershell
.venv\Scripts\python -m bench.run
.venv\Scripts\python -m bench.run --model --n 72
```

On macOS / Linux use `.venv/bin/python -m bench.run` and `.venv/bin/python -m bench.run --model --n 72`. The first writes `bench/results/results.md`, replacing the existing file; the `--model` run writes `bench/results/results_model.md`. A repeat with a different seed can be kept in its own folder with `--out` (the seed-20261301 run below lives in `bench/results/seed_20261301/`). Options:

| Option | Effect |
|---|---|
| `--model` | Uses the model: saved outputs in `bench/saved/` are replayed with no key (`--model --n 72` reproduces the committed file); `GEMINI_API_KEY` is needed only for cases without a saved reply |
| `--n`, `--seed` | Number of synthetic cases (default 200) and seed |
| `--out` | Write results to another folder |
| `--heldout` | Also score the held-out real offers. Run once, after everything is frozen |

`python -m bench.checks` prints the stricter comparisons below. It needs no key and writes no file.

### Results

Copied from [`bench/results/results.md`](bench/results/results.md) (200 synthetic cases, seed 20261222, regex extraction), [`bench/results/results_model.md`](bench/results/results_model.md) (72 synthetic cases, seed 20261222, model extraction, written by the `--model --n 72` run) and [`bench/results/seed_20261301/results.md`](bench/results/seed_20261301/results.md) (200 synthetic cases, seed 20261301, regex extraction, a fresh-seed repeat).

**These are synthetic cases only, not real-world accuracy.** Ground truth is our own engine applied to hidden true values, so the engine scores itself. The ad text is rendered from a few templates, which flatters parsers — the regex parser and the templates were written together. Cases counted as in range have true values inside the app's assumption ranges, so their coverage is by construction.

The 72 cases are the first 72 of the same 200, so the two seed-20261222 runs are not independent; only seed 20261301 is a fresh sample. 95% Wilson intervals are in each results file. They cover sampling from our generator only, not real offers.

#### Stricter checks

From `python -m bench.checks`. Two things in the tables further down flatter us, and these rows correct them. Midpoint fill and `missing=0` answer with no question while we are shown after one, so here midpoint fill also gets the answer to our question. And when a point baseline assumes waived interest, a monthly payment that does not clear the price makes our engine return "can't tell" (28, 8 and 24 cases for `missing=0`; 11, 7 and 14 for midpoint fill, in the order of the columns), so here that payment is dropped. The committed results files keep the original scoring.

| decision accuracy (95% Wilson interval) | 200, seed 20261222 | first 72 of those, model extraction | 200, seed 20261301 |
|---|---|---|---|
| always answer "pay now", no question | 56.5% (49.6 to 63.2) | 61.1% (49.6 to 71.5) | 57.5% (50.6 to 64.1) |
| `missing=0`, no question | 48.5% (41.7 to 55.4) | 40.3% (29.7 to 51.8) | 46.0% (39.2 to 52.9) |
| midpoint fill, no question | 65.5% (58.7 to 71.7) | 72.2% (61.0 to 81.2) | 63.5% (56.6 to 69.9) |
| random question, forced choice (mean of 20 orders) | 69.5% | 73.2% | 71.7% |
| midpoint fill given the answer to our question | 74.5% (68.0 to 80.0) | 83.3% (73.1 to 90.2) | 75.0% (68.6 to 80.5) |
| always ask what the buyer would do with the money, forced choice | 78.0% (71.8 to 83.2) | 81.9% (71.5 to 89.1) | 79.5% (73.4 to 84.5) |
| ours, one question, forced choice | 76.0% (69.6 to 81.4) | 87.5% (77.9 to 93.3) | 78.5% (72.3 to 83.6) |

- **Our question picker is not shown to beat a fixed first question.** Always asking what the buyer would do with the money does about as well (exact McNemar p = 0.52, 0.22 and 0.84). It does better than a random question on average.
- **Our grid is not shown to beat a midpoint guess that gets the same answer** (p = 0.71, 0.25 and 0.19). What the grid adds is a range and the option to say "can't tell".
- **"Wrong 0.0%" at 0 or 1 question mostly means we did not answer.** After all useful questions we gave a definite verdict in 107, 43 and 122 cases, and 4, 0 and 0 of those were false (95% intervals 1.5% to 9.2%, 0.0% to 8.2% and 0.0% to 3.1%).
- **Field F1 includes price and months**, which every ad states. Without them, in the 72-case run: ours 0.927, model asked directly 0.870, regex parser 0.856.
- **"Model asked directly" is not a fair contest on decisions.** It gets no assumption ranges and no follow-up question, and the true decision depends on the buyer's alternative, which it is told is unknown. It answered "same" in 28 of 72 cases, and no case has that truth. Its 65.3% wrong should not be read as a failure rate of the model.

#### 200 synthetic cases (regex extraction, seed 20261222)

200 cases, seed 20261222; 60 have at least one true value outside the app's assumption ranges. In this run our model extractor and "model asked directly" were not run (they are run in the 72-case run below), so the rows below use the regex parser's extraction (field F1 0.941, missing-term recall 100.0%) and compare only missing-term handling and question choice.

Estimates and decisions (extraction: regex parser):

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0622 | 1.0% | 60.0% | 0.0% | 95.0% | 0.2664 |
| ours | 1 | 0.0469 | 12.0% | 76.0% | 0.0% | 96.5% | 0.1990 |
| missing=0 | 0 | 0.1121 | 43.0% | - | 43.0% | - | - |
| midpoint fill | 0 | 0.0776 | 63.0% | - | 31.5% | - | - |
| always ask cash price | 0 | 0.0622 | 1.0% | 60.0% | 0.0% | 95.0% | 0.2664 |
| always ask cash price | 1 | 0.0537 | 9.0% | 67.5% | 0.0% | 96.5% | 0.2034 |
| random question order | 0 | 0.0622 | 1.0% | 60.0% | 0.0% | 95.0% | 0.2664 |
| random question order | 1 | 0.0571 | 5.5% | 65.5% | 0.0% | 92.5% | 0.2124 |
| model asked directly | 0 | not run | not run | not run | not run | not run | not run |

Questions needed for a definite verdict ("Always ask cash price" asks that one question only. "Accuracy (all)" counts undecided cases as incorrect; "accuracy when decided" only counts the cases a method decided.):

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 53.5% | 2.43 | 51.5% | 96.3% |
| always ask cash price | 9.0% | 0.89 | 9.0% | 100.0% |
| random question order | 50.5% | 2.85 | 48.5% | 96.0% |

Our ranges by whether the case has an out-of-range true value:

| subset | n | range coverage | range width |
|---|---|---|---|
| all values in range | 140 | 100.0% | 0.2778 |
| some value outside | 60 | 83.3% | 0.2397 |

#### 72 synthetic cases (model extraction, seed 20261222)

72 cases, seed 20261222; 22 have at least one true value outside the app's assumption ranges. Extraction uses the Gemini API model `gemini-3.5-flash-lite`; 0 of 72 calls failed, and failures count as nothing extracted. "Model asked directly" answered 72 of 72; unanswered count as not correct. `bench/saved/direct` holds 168 saved replies, but 72 cases are reported in [`bench/results/results_model.md`](bench/results/results_model.md).

Extraction:

The extraction rules were adjusted after looking at errors on synthetic cases, including some of these 72, so this score is not an independent test.

| extractor | field F1 | missing-term recall |
|---|---|---|
| ours (model) | 0.970 | 98.3% |
| regex parser | 0.943 | 100.0% |
| model asked directly | 0.941 | 85.6% |

Estimates and decisions (extraction: model):

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0614 | 2.8% | 65.3% | 0.0% | 90.3% | 0.2424 |
| ours | 1 | 0.0484 | 18.1% | 87.5% | 0.0% | 94.4% | 0.1711 |
| missing=0 | 0 | 0.1271 | 36.1% | - | 52.8% | - | - |
| midpoint fill | 0 | 0.0670 | 66.7% | - | 23.6% | - | - |
| always ask cash price | 0 | 0.0614 | 2.8% | 65.3% | 0.0% | 90.3% | 0.2424 |
| always ask cash price | 1 | 0.0482 | 13.9% | 68.1% | 0.0% | 98.6% | 0.1792 |
| random question order | 0 | 0.0614 | 2.8% | 65.3% | 0.0% | 90.3% | 0.2424 |
| random question order | 1 | 0.0591 | 6.9% | 66.7% | 0.0% | 90.3% | 0.1892 |
| model asked directly | 0 | 0.1530 | 31.9% | - | 65.3% | - | - |

Questions needed for a definite verdict:

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 59.7% | 2.16 | 59.7% | 100.0% |
| always ask cash price | 13.9% | 0.80 | 13.9% | 100.0% |
| random question order | 56.9% | 2.66 | 56.9% | 100.0% |

Our ranges by whether the case has an out-of-range true value:

| subset | n | range coverage | range width |
|---|---|---|---|
| all values in range | 50 | 98.0% | 0.2485 |
| some value outside | 22 | 72.7% | 0.2286 |

#### 200 synthetic cases (regex extraction, fresh seed 20261301)

A repeat on a fresh seed: 200 cases, seed 20261301; 50 have at least one true value outside the app's assumption ranges. Model extraction and "model asked directly" were not run (saved outputs for 0 of 200 cases), so the rows use the regex parser's extraction (field F1 0.951, missing-term recall 100.0%) and compare only missing-term handling and question choice.

Estimates and decisions (extraction: regex parser):

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0658 | 0.5% | 65.5% | 0.0% | 96.5% | 0.2748 |
| ours | 1 | 0.0538 | 11.5% | 78.5% | 0.0% | 96.0% | 0.2040 |
| missing=0 | 0 | 0.1170 | 41.5% | - | 46.5% | - | - |
| midpoint fill | 0 | 0.0770 | 58.0% | - | 35.0% | - | - |
| always ask cash price | 0 | 0.0658 | 0.5% | 65.5% | 0.0% | 96.5% | 0.2748 |
| always ask cash price | 1 | 0.0565 | 6.5% | 71.0% | 0.0% | 99.5% | 0.2085 |
| random question order | 0 | 0.0658 | 0.5% | 65.5% | 0.0% | 96.5% | 0.2748 |
| random question order | 1 | 0.0523 | 8.0% | 70.0% | 0.0% | 96.0% | 0.2064 |
| model asked directly | 0 | not run | not run | not run | not run | not run | not run |

Questions needed for a definite verdict:

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 61.0% | 2.43 | 61.0% | 100.0% |
| always ask cash price | 6.5% | 0.92 | 6.5% | 100.0% |
| random question order | 57.5% | 2.73 | 57.5% | 100.0% |

Our ranges by whether the case has an out-of-range true value:

| subset | n | range coverage | range width |
|---|---|---|---|
| all values in range | 150 | 100.0% | 0.2584 |
| some value outside | 50 | 86.0% | 0.3241 |

#### Notes on the columns

Cost error and range width are fractions of the price. Decision accuracy counts "can't tell" as not correct; "wrong" is a definite verdict that is false. Forced-choice accuracy is the grid majority: when the engine says "can't tell", it forces a decision from the simulated buyers' pay-now share. Only methods that run the grid have a forced-choice figure and a range (`ours`, `always ask cash price`, `random question order`); `missing=0`, `midpoint fill` and `model asked directly` answer from a point estimate, so their cells are "-". Our 0-question decision accuracy is low because with no questions we answer "can't tell" rather than guess; `missing=0` and `midpoint fill` usually give a definite verdict, so they are correct more often but also wrong far more often (43.0% and 31.5% wrong in the seed-20261222 200-case run, 52.8% and 23.6% in the 72-case run, 46.5% and 35.0% in the seed-20261301 run). When a decision must be made, compare the forced-choice column instead.

Where a baseline beats us (averages), seed-20261222 200-case run:

- `missing=0` beats us on decision accuracy, 0 questions: 0.4300 vs 0.0100
- `midpoint fill` beats us on decision accuracy, 0 questions: 0.6300 vs 0.0100

Where a baseline beats us (averages), 72-case model run:

- `regex parser` beats us on missing-term recall: 1.0000 vs 0.9834
- `missing=0` beats us on decision accuracy, 0 questions: 0.3611 vs 0.0278
- `midpoint fill` beats us on decision accuracy, 0 questions: 0.6667 vs 0.0278
- `always ask cash price` beats us on cost error / price, 1 question: 0.0482 vs 0.0484
- `always ask cash price` beats us on range coverage, 1 question: 0.9861 vs 0.9444
- `model asked directly` beats us on decision accuracy: 0.3194 vs 0.0278

Where a baseline beats us (averages), seed-20261301 200-case run:

- `missing=0` beats us on decision accuracy, 0 questions: 0.4150 vs 0.0050
- `midpoint fill` beats us on decision accuracy, 0 questions: 0.5800 vs 0.0050
- `always ask cash price` beats us on range coverage, 1 question: 0.9950 vs 0.9600
- `random question order` beats us on cost error / price, 1 question: 0.0523 vs 0.0538

**Real offers:** not run. 0 of 25 development slots are filled, and the held-out set has not been read. See [`bench/offers/COLLECTING.md`](bench/offers/COLLECTING.md) for what to collect. No real-world accuracy is claimed.

## Limitations

- Only 5 of 13 assumption ranges are fully sourced, each from a single lender or program (see Assumption ranges). The ranges were widened after an earlier benchmark run, which raises range coverage on synthetic cases; it is not an accuracy gain on real offers.
- Results depend on the ranges chosen. A true value outside a range can fall outside the result.
- Synthetic cases counted as in range have true values inside the app's assumption ranges, so their range coverage is by construction.
- The grid samples points, weights them equally and is not a probability model.
- The schedules are simplified. Real plans may differ in billing dates, day counts, rounding, minimum-payment rules, late fees, penalty rates, foreclosure charges, taxes and refunds. Late or missed payments are not modelled. US deferred interest is tracked monthly without daily compounding, so the modelled interest is likely low.
- The India calculation adds 18% GST to interest; whether that GST applies to non-card EMIs is unverified.
- Only India and US offers, in English.
- Model extraction can misread an offer, especially from a screenshot.
- The API accepts plans of up to 120 months.
- There is no rate limit or login. If you host the app publicly with a model key, anyone who can reach it can use up the key's quota.
- Not built: accounts, Hindi, live URL scanning, payments, a business dashboard.

## What to verify before acting

1. The price on the plan and the price if you pay in full today, for the same item.
2. The processing or plan fee and any tax on it.
3. For EMI: the bank's interest rate, and the tax on that interest, in your card or loan terms.
4. For US promotions: whether interest is deferred or waived, the APR, the promotion end date, and the payment that clears the balance in time.
5. The lender's full terms (such as the KFS where one applies), including late-payment and early-closure charges.
6. Every term the app read from your offer, against the offer itself.
7. The current text and scope of any rule cited, with a qualified adviser.

## Attribution

- Libraries: [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/), [python-multipart](https://github.com/Kludex/python-multipart), [HTTPX](https://www.python-httpx.org/), [pytest](https://pytest.org/), and [Playwright](https://playwright.dev/python/) for the optional browser tests. Versions are pinned in `requirements.txt`.
- Model: Google Gemini API (default `gemini-3.5-flash-lite`), used only to extract terms, and in the benchmark's "model asked directly" baseline.
- References: the three Reserve Bank of India pages listed above.
- Sample offers are fictional, with invented brands.
- This project was developed with AI assistance.

## Licence

MIT, see [LICENSE](LICENSE).

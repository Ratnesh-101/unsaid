# Unsaid

Unsaid reads a "0%" or "no-cost EMI" offer, shows which cost terms the ad leaves out, asks the one question most likely to change the answer, and says when paying now costs less.

This is education, not financial or legal advice.

## Problem

An offer can say "0%" or "no-cost" and still leave out terms that decide what it costs: a processing fee, the bank's interest rate behind the EMI, a discount given up, or interest charged back to the purchase date. A missing term is not a zero. Unsaid keeps it blank, shows the range of outcomes under stated assumptions, and lets you narrow it.

## Who it is for

- A buyer looking at an instalment offer in India or the US.
- A seller or marketer who wants to check their own offer copy for unstated cost terms (the `/precheck` page).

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

Then open <http://127.0.0.1:8000>. The Windows line was tested on a copy of the project on Windows 11 with Python 3.13. The macOS / Linux line has not been tested.

Tests (`232 passed`):

```powershell
.venv\Scripts\python -m pytest -q
```

On macOS / Linux use `.venv/bin/python -m pytest -q`.

### What works without a key

| Works without a key | Needs `GEMINI_API_KEY` |
|---|---|
| The three sample offers (fictional ads with saved terms) | Reading your own pasted offer text |
| Correcting terms, answering questions, editing assumptions | Reading your own screenshot (PNG, JPEG or WebP, up to 5 MB) |
| Precheck on a sample offer | Precheck on your own copy |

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
| `app/extract.py` | Prompt, schema and validation of extracted terms |
| `app/engine.py` | Schedules, present value, break-even, APR |
| `app/scenarios.py` | Scenario grid, verdict, question picker |
| `app/assumptions.py` | Loads and validates assumption ranges and your edits |
| `app/precheck.py` | Report on unstated terms, suggested wording, references |
| `static/` | Front end with no framework |
| `bench/` | Benchmark, baselines and collection templates |
| `tests/` | pytest suite |

There is no database and no account system.

Each extracted term is marked `stated`, `missing` or `ambiguous`. For pasted text, a term counts as stated only if the model's quoted snippet appears word for word in the ad. For a screenshot there is no text to match against, so check those values yourself.

Privacy: when you use your own offer, its text or image is sent to Google's Gemini API (the request sets `store: false`). The app keeps uploads in memory and does not save them. Do not upload anything with personal data.

## Data sources

### Assumption ranges: all unverified

The ranges in [`data/assumptions.v1.json`](data/assumptions.v1.json) have **no source**. Each is marked `unverified`, with an empty `source_url` and a note on what to collect. They are assumptions, not market data, quotes or probabilities. You can edit them in the app.

| Term | India | US |
|---|---|---|
| Fee | ₹0 to ₹999 | $0 to $50 |
| Bank rate behind the EMI, per year | 13% to 18% | not used |
| APR behind the promotion | not used | 20% to 36% |
| Monthly payment | not used | 3% of price up to the payment that clears the balance in time |
| Discount given up | 0% to 10% of price | 0% to 5% of price |
| Return on savings, per year | 3% to 7% | 0% to 4.5% |
| Cost of borrowing, per year | 11% to 24% | 8% to 36% |
| Card balance rate, per year | 30% to 45% | 20% to 30% |

The India calculation also applies 18% GST to interest and to the processing fee. This is a constant in `app/engine.py`; verify it for your case.

The lower end of the US monthly payment range is capped at half the clearing payment, unless you edit it.

### Reserve Bank of India pages

These appear only in the precheck report for Indian offers. Both were recorded as accessed on 2026-12-22.

| Page | What it is cited for | Scope and limits |
|---|---|---|
| [Key Facts Statement (KFS) for Loans & Advances, RBI/2024-25/18, April 15, 2024](https://rbi.org.in/scripts/NotificationUser.aspx?Id=12663&Mode=0) | Paras 6 and 8: APR includes all charges; charges not in the KFS cannot be levied without explicit consent | Retail and MSME term loans of the regulated entities it addresses, new loans sanctioned on or after October 1, 2024. Credit card receivables are exempt. It governs a pre-contract statement to borrowers, not advertising. Not checked: whether later Directions replaced or consolidated it |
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

### US (deferred or waived interest)

- **Deferred:** each month `balance * APR / 12` is tracked on the unpaid balance. You pay the monthly payment. If a balance remains after month `N`, the model assumes you pay it then, together with all the tracked interest. If the balance is cleared, no interest is charged.
- **Waived:** `N` equal payments of `P / N`, no interest.
- A fee is added to the first payment.

### Comparison

```text
PV          = sum of O_m / (1 + a/12)^m
advantage   = PV - (P - D)                     (positive: paying now costs less)
extra cost  = sum of O_m - P + D               (undiscounted)
break-even  = P - PV                           (discount at which both cost the same)
nominal APR = 12 * i, where sum of O_m / (1 + i)^m = P - D
```

### Grid and weighting

- Each unstated money or rate term takes 5 evenly spaced values across its range (one value if the range is a single point).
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
```

On macOS / Linux use `.venv/bin/python -m bench.run`. It writes `bench/results/results.md`, replacing the existing file. Options:

| Option | Effect |
|---|---|
| `--model` | Allows live model calls (needs `GEMINI_API_KEY`); saved outputs in `bench/saved/` are reused |
| `--n`, `--seed` | Number of synthetic cases (default 200) and seed |
| `--out` | Write results to another folder |
| `--heldout` | Also score the held-out real offers. Run once, after everything is frozen |

### Results

Copied from [`bench/results/results.md`](bench/results/results.md) (200 synthetic cases, regex extraction) and [`bench/results/results_model.md`](bench/results/results_model.md) (48 synthetic cases, model extraction).

**These are synthetic cases only, not real-world accuracy.** Ground truth is our own engine applied to hidden true values, so the engine scores itself. The ad text is rendered from a few templates, which flatters parsers — the regex parser and the templates were written together.

#### 200 synthetic cases (regex extraction)

200 cases, seed 20261222; 90 have at least one true value outside the generator's in-range bounds. In this run our model extractor and "model asked directly" were not run (they are run in the 48-case run below), so the rows below use the regex parser's extraction (field F1 0.941, missing-term recall 100.0%) and compare only missing-term handling and question choice.

Estimates and decisions (extraction: regex parser):

| method | questions | cost error | decision accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|
| ours | 0 | 0.0574 | 1.0% | 0.0% | 91.5% | 0.2122 |
| ours | 1 | 0.0455 | 17.5% | 0.0% | 90.0% | 0.1680 |
| missing=0 | 0 | 0.1121 | 48.0% | 52.0% | - | - |
| midpoint fill | 0 | 0.0607 | 69.0% | 31.0% | - | - |
| always ask cash price | 0 | 0.0574 | 1.0% | 0.0% | 91.5% | 0.2122 |
| always ask cash price | 1 | 0.0455 | 9.5% | 0.0% | 89.5% | 0.1492 |
| random question order | 0 | 0.0574 | 1.0% | 0.0% | 91.5% | 0.2122 |
| random question order | 1 | 0.0533 | 7.5% | 0.0% | 87.5% | 0.1732 |
| model asked directly | 0 | not run | not run | not run | not run | not run |

Questions needed for a definite verdict:

| method | decided | mean questions when decided | accuracy once stopped |
|---|---|---|---|
| ours | 72.0% | 2.28 | 69.5% |
| always ask cash price | 9.5% | 0.89 | 9.5% |
| random question order | 71.0% | 2.98 | 68.5% |

Our ranges by whether the case has an out-of-range true value:

| subset | n | range coverage | range width |
|---|---|---|---|
| all values in range | 110 | 100.0% | 0.2138 |
| some value outside | 90 | 81.1% | 0.2104 |

#### 48 synthetic cases (model extraction)

48 cases, seed 20261222; 26 have at least one true value outside the generator's in-range bounds. Extraction uses the Gemini API model `gemini-3.5-flash-lite`; 0 of 48 calls failed, and failures count as nothing extracted. "Model asked directly" answered 48 of 48; unanswered count as not correct.

Extraction:

| extractor | field F1 | missing-term recall |
|---|---|---|
| ours (model) | 0.971 | 98.2% |
| regex parser | 0.940 | 100.0% |
| model asked directly | 0.951 | 87.4% |

Estimates and decisions (extraction: model):

| method | questions | cost error | decision accuracy | wrong | range coverage | range width |
| --- | --- | --- | --- | --- | --- | --- |
| ours | 0 | 0.0619 | 4.2% | 0.0% | 83.3% | 0.1813 |
| ours | 1 | 0.0515 | 16.7% | 0.0% | 77.1% | 0.1295 |
| missing=0 | 0 | 0.1162 | 35.4% | 64.6% | - | - |
| midpoint fill | 0 | 0.0587 | 77.1% | 22.9% | - | - |
| always ask cash price | 0 | 0.0619 | 4.2% | 0.0% | 83.3% | 0.1813 |
| always ask cash price | 1 | 0.0442 | 16.7% | 0.0% | 83.3% | 0.1177 |
| random question order | 0 | 0.0619 | 4.2% | 0.0% | 83.3% | 0.1813 |
| random question order | 1 | 0.0516 | 10.4% | 0.0% | 79.2% | 0.1383 |
| model asked directly | 0 | 0.1604 | 37.5% | 58.3% | - | - |

Questions needed for a definite verdict:

| method | decided | mean questions when decided | accuracy once stopped |
| --- | --- | --- | --- |
| ours | 75.0% | 2.17 | 75.0% |
| always ask cash price | 16.7% | 0.75 | 16.7% |
| random question order | 75.0% | 2.67 | 75.0% |

Our ranges by whether the case has an out-of-range true value:

| subset | n | range coverage | range width |
| --- | --- | --- | --- |
| all values in range | 22 | 100.0% | 0.1980 |
| some value outside | 26 | 69.2% | 0.1672 |

Cost error and range width are fractions of the price. Decision accuracy counts "can't tell" as not correct; "wrong" is a definite verdict that is false. Our 0-question decision accuracy is low because with no questions we answer "can't tell" rather than guess; `missing=0` and `midpoint fill` always guess a definite verdict, so they are correct more often but also wrong far more often (52.0% and 31.0% wrong in the 200-case run, 64.6% and 25.0% in the 48-case run).

Where a baseline beats us (averages), 200-case run:

- `missing=0` beats us on decision accuracy, 0 questions: 0.4800 vs 0.0100
- `midpoint fill` beats us on decision accuracy, 0 questions: 0.6900 vs 0.0100
- `always ask cash price` beats us on range width / price, 1 question: 0.1492 vs 0.1680

Where a baseline beats us (averages), 48-case run:

- `regex parser` beats us on missing-term recall: 1.0000 vs 0.9820
- `missing=0` beats us on decision accuracy, 0 questions: 0.3542 vs 0.0417
- `midpoint fill` beats us on cost error / price, 0 questions: 0.0587 vs 0.0619
- `midpoint fill` beats us on decision accuracy, 0 questions: 0.7708 vs 0.0417
- `always ask cash price` beats us on cost error / price, 1 question: 0.0442 vs 0.0515
- `always ask cash price` beats us on range coverage, 1 question: 0.8333 vs 0.7708
- `always ask cash price` beats us on range width / price, 1 question: 0.1177 vs 0.1295
- `random question order` beats us on range coverage, 1 question: 0.7917 vs 0.7708
- `model asked directly` beats us on decision accuracy: 0.3750 vs 0.0417

**Real offers:** not run. 0 of 25 development slots are filled, and the held-out set has not been read. See [`bench/offers/COLLECTING.md`](bench/offers/COLLECTING.md) for what to collect. No real-world accuracy is claimed.

## Limitations

- No assumption range is sourced or verified.
- Results depend on the ranges chosen. A true value outside a range can fall outside the result.
- The grid samples points, weights them equally and is not a probability model.
- The schedules are simplified. Real plans may differ in billing dates, day counts, rounding, minimum-payment rules, late fees, penalty rates, foreclosure charges, taxes and refunds. Late or missed payments are not modelled.
- Only India and US offers, in English.
- Model extraction can misread an offer, especially from a screenshot.
- The API accepts plans of up to 120 months.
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

- Libraries: [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/), [python-multipart](https://github.com/Kludex/python-multipart), [HTTPX](https://www.python-httpx.org/), [pytest](https://pytest.org/). Versions are pinned in `requirements.txt`.
- Model: Google Gemini API (default `gemini-3.5-flash-lite`), used only to extract terms, and in the benchmark's "model asked directly" baseline.
- References: the two Reserve Bank of India pages listed above.
- Sample offers are fictional, with invented brands.
- This project was developed with AI assistance.

## Licence

MIT License

Copyright (c) 2026 Unsaid contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

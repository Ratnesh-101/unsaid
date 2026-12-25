# Unsaid

**Live demo:** https://unsaid-l1mg.onrender.com (no sign-up). Free hosting: the first load can take about a minute.

Unsaid reads a "0%" or "no-cost EMI" offer and marks the cost terms the ad does not state. It asks one question and says when paying now costs less, or that it can't tell yet.

This is education, not financial or legal advice. All offers shown are fictional.

<img src="docs/screenshots/2-result.png" width="300" alt="Can't tell yet: the shop ad beside the price tag, with yellow gaps marking the money the ad does not mention">

Run it (no API key needed), then open <http://127.0.0.1:8000>:

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -r requirements.txt; .venv\Scripts\python -m uvicorn app.main:app
```

Three things to try:

1. On the phone offer that loads first, press **Print the real price tag**, then answer the amount question with the slider (it previews the tag without committing) and watch the split bar and the yellow gaps change.
2. Tap an underlined number on the phone offer to see the cash flows and source behind it.
3. Open `/precheck`, run a sample and print the one-page report.

**Headline result (synthetic only):** on varied wording the model reads cost terms with F1 0.691, against 0.201 for our no-key pattern reader and 0.255 for a regex parser. It still states some values wrongly: 10 on 100 cases (3.3% of stated values) once words we copied from those test wordings are removed from our safety check. Its advantage is in reading, not in deciding: our decision method is not shown to beat simple rules.

[Recorded walkthrough](docs/demo.webm) · [Benchmarks](docs/benchmark.md) · [Deploy steps](docs/deploy.md) · [Interview guide](docs/interview-guide.md)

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

Tests: `526 passed` on Windows with `requirements-dev.txt` and Edge. The browser tests use Edge, or Playwright's Chromium if Edge is missing, and are skipped when neither is installed.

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

Without a key the pattern reader (`app/regex_reader.py`) reads only plain wording. It is separate from the benchmark's regex parser. On harder synthetic wording its cost-term F1 is 0.217 (200 cases, see [hard.md](bench/results/hard.md)); it has not been measured on real offers. It can miss a term or misread an unusual ad, so check every value it fills in.

If the model is busy or fails, pasted text is read by the same pattern reader and the app says so; screenshots still need the model.

Docker (no key): `docker build -t unsaid .` then `docker run -p 10000:10000 unsaid`. CI builds and starts the image.

To test on real offers by hand: `python -m bench.collect list` (see [COLLECTING.md](bench/offers/COLLECTING.md)).

### Environment variables

| Name | Needed | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Only for your own text or images | Key for the Gemini API |
| `UNSAID_RATE_LIMIT` | No | Reading requests a minute per address. Default: 30 |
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

If the stated instalments total more than the price (by more than ₹1 a month), the offer is treated as interest-bearing: the instalments are the cash flows. The yearly rate they imply is worked out and shown, and used for the GST on interest unless the ad states a rate.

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

All results are synthetic; no real offer has been measured. Full tables, baselines and method: [docs/benchmark.md](docs/benchmark.md).

- **Reading terms** from wording a language model wrote without being shown the parsers (first 100 report cases; the false-stated column for our readers is flattered, see [the caveat](docs/benchmark.md)):

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.201 | 100.0% | 0 | 0.0% | 0.0%..2.3% |
| benchmark regex parser | 0.255 | 91.6% | 77 | 29.4% | 24.2%..35.2% |
| model | 0.691 | 100.0% | 0 | 0.0% | 0.0%..1.3% |

- **Decisions:** our question picker is not shown to beat always asking what the buyer would do with the money, and our grid is not shown to beat a midpoint guess given the same answer (`python -m bench.checks`). What the grid adds is a range and the option to say "can't tell". Looking two questions ahead did worse and was dropped.
- **Real offers:** not run. 0 of 25 development slots are filled and the held-out set has not been read.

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
- There is no login. If you host the app publicly with a model key, anyone who can reach it can use up the key's quota. The per-address rate limit slows that but does not stop it.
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

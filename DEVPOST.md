# Unsaid: what the 0% offer leaves out

**Live demo:** https://unsaid-l1mg.onrender.com (no sign-up). Free hosting: the first load can take about a minute.

**Tagline:** See what a 0% or no-cost EMI ad doesn't say, and when paying now is cheaper.

**Code:** https://github.com/Ratnesh-101/unsaid · **Walkthrough video:** `docs/demo.webm` in the repo

## Problem

"0%" and "no-cost EMI" ads state a headline and often leave out what decides the cost: the processing fee, the lender's rate behind the EMI, the tax on interest, a discount you give up, or interest charged back to the purchase date.

## Users

A shopper, on a phone, in India or the US, deciding whether to pay now or over time.

The buyer for the second view is the compliance or product lead who approves offer copy at a pay-later or checkout provider. `/precheck` lists the unstated terms, an assumed cost range for each, wording with blanks and RBI paragraphs with their scope, on one printed page. That this person would pay is a hypothesis: there are no interviews, customers or market figures. An interview guide with an empty results table is in the repo.

## Data sources

- Assumption ranges, each with a source link, access date and status. Of 13, 5 are sourced, 6 partly sourced and 2 unverified.
- Three Reserve Bank of India pages, for Indian offers only.
- Fictional sample offers and seeded synthetic test sets. No real offers, no personal data.

## AI methods

One hosted model (Google Gemini, `gemini-3.5-flash-lite`) reads terms from text or a screenshot. It never calculates.

- Every stated value must appear in a quoted snippet, and for pasted text the snippet must appear in the ad.
- The sentence around the quote must be about that term and not hedged, or the value is marked ambiguous.
- Wording such as "if paid in full" blocks "interest waived".
- Without a key, or when the model is busy or fails, pasted text is read by a simple pattern reader that says so.

AI tools were also used to help write the code and text of this project.

## Design choices

- All money maths is plain Python: Indian EMI with GST, US deferred interest, present value, break-even discount, nominal APR, and the rate implied by instalments that total more than the price.
- A missing term is never zero. It gets a range, weighted equally and labelled as not a probability.
- The first screen is the real price tag: the shop ad hangs beside a price tag, and yellow gaps show the money the ad does not mention, drawn to one scale. The phone offer loads first.
- "Can't tell" is a real answer. The app never says what you should do.

## Results against baselines (synthetic only)

**Reading terms.** Wording written by a language model that was not shown the parsers; we wrote its instructions and dropped the sentences that did not fit. 100 cases, truth known by construction.

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.201 | 100.0% | 0 | 0.0% | 0.0%..2.3% |
| benchmark regex parser | 0.255 | 91.6% | 77 | 29.4% | 24.2%..35.2% |
| model | 0.691 | 100.0% | 0 | 0.0% | 0.0%..1.3% |

The model is well ahead of both pattern readers. The zeros under "false stated" are **not** a held-out result: our snippet check contains words from these very wordings. With those words removed the model states 10 false values (3.3%) and the no-key reader 2, and the model's F1 is 0.669.

**Decisions.** 72 templated cases scored against our own engine, which is circular.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0614 | 2.8% | 65.3% | 0.0% | 90.3% | 0.2424 |
| ours | 1 | 0.0484 | 18.1% | 87.5% | 0.0% | 94.4% | 0.1711 |
| missing=0 | 0 | 0.1271 | 36.1% | - | 52.8% | - | - |
| midpoint fill | 0 | 0.0670 | 66.7% | - | 23.6% | - | - |
| always ask cash price | 1 | 0.0482 | 13.9% | 68.1% | 0.0% | 98.6% | 0.1792 |
| model asked directly | 0 | 0.1530 | 31.9% | - | 65.3% | - | - |

- Where baselines beat us: before any question we usually say "can't tell", so methods that guess are right more often, and also wrong more often.
- Our question picker is **not** shown to beat always asking what the buyer would do with the money.
- Our grid is **not** shown to beat a midpoint guess given the same answer. It adds a range and the option to say "can't tell".
- A two-question lookahead, tested on an unseen seed with the method fixed in advance, was worse (73.0% vs 84.5%) and was dropped.

## Limitations and risks

- **Not tested on any real offer.** A collection and scoring tool is ready; the 25 development and 15 held-out slots are empty.
- A verdict can be false when a true value lies outside the assumed range.
- Offers can be misread, especially screenshots. The user confirms every term before any result.
- Schedules are simplified: no late payments or early closure; US deferred interest is likely understated; GST on interest may not apply to non-card EMIs (unverified).
- With a model key set, pasted text and images go to Google's Gemini API.

## Attribution

Python 3.13, FastAPI, Uvicorn, python-multipart, HTTPX, pytest and Playwright; plain HTML, CSS, JavaScript and SVG; Google Gemini API; Reserve Bank of India pages and the lender and regulator pages linked in `data/assumptions.v1.json`. Sample offers and brands are invented. Licence: MIT.

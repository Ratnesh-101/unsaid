# Benchmarks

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

Copied from [`bench/results/results.md`](../bench/results/results.md) (200 synthetic cases, seed 20261222, regex extraction), [`bench/results/results_model.md`](../bench/results/results_model.md) (72 synthetic cases, seed 20261222, model extraction, written by the `--model --n 72` run) and [`bench/results/seed_20261301/results.md`](../bench/results/seed_20261301/results.md) (200 synthetic cases, seed 20261301, regex extraction, a fresh-seed repeat).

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

72 cases, seed 20261222; 22 have at least one true value outside the app's assumption ranges. Extraction uses the Gemini API model `gemini-3.5-flash-lite`; 0 of 72 calls failed, and failures count as nothing extracted. "Model asked directly" answered 72 of 72; unanswered count as not correct. `bench/saved/direct` holds 168 saved replies, but 72 cases are reported in [`bench/results/results_model.md`](../bench/results/results_model.md).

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

**Real offers:** not run. 0 of 25 development slots are filled, and the held-out set has not been read. See [`bench/offers/COLLECTING.md`](../bench/offers/COLLECTING.md) for what to collect. No real-world accuracy is claimed.


## Harder wording from a second writer

`python -m bench.hard` builds ads from wordings a language model wrote when given only the meaning of each sentence type, never a parser pattern. It is not fully independent: the developer wrote those instructions, having seen the patterns, and removed the sentences whose label did not fit. The truth is known by construction. Cost-term F1 leaves out price and months. Full output: [`bench/results/hard.md`](../bench/results/hard.md).

**The report half is not held out for the snippet check.** The developer read all the wordings before writing it, and some of its words match only report sentences. The last table below removes those words.

All 200 report cases, no model:

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.217 | 100.0% | 0 | 0.0% | 0.0%..1.1% |
| benchmark regex parser | 0.265 | 89.7% | 150 | 28.1% | 24.5%..32.1% |

The first 100 of them, all three readers:

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.201 | 100.0% | 0 | 0.0% | 0.0%..2.3% |
| benchmark regex parser | 0.255 | 91.6% | 77 | 29.4% | 24.2%..35.2% |
| model | 0.691 | 100.0% | 0 | 0.0% | 0.0%..1.3% |

- The model reads far more of the terms than either pattern reader. Its F1 is still well below its figure on the templated set: varied wording is much harder.
- **The snippet check.** `app/extract.py` marks a value ambiguous when the quote's sentence is hedged or about something else. Its zero false values above owe to words taken from the test sentences. The same 100 cases with those words removed:

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.199 | 99.0% | 2 | 1.2% | 0.3%..4.4% |
| model | 0.669 | 95.1% | 10 | 3.3% | 1.8%..5.9% |

  The model's 10 false values there equal what the same replies gave with no check at all, so we cannot claim the check reduces false values on unseen wording. Removing words is not the same as never having read the sentences; a clean measurement needs new wordings that nobody reads first.
- The published 72-case and 200-case tables did not change.
- This is still synthetic, and the sentences are shorter and tidier than real fine print.

## Two-question lookahead: a negative result

The method and metric were committed before the test run ([protocol](lookahead-protocol.md)). On a seed never used before, choosing the first question by looking two ahead was **worse** than the current picker: 73.0% against 84.5% forced-choice accuracy after two answers ([full output](lookahead-result.md)). The picker is unchanged.

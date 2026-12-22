# OfferBench results

## Synthetic stress set

48 SYNTHETIC cases, seed 20261222; 25 have at least one true value outside the generator's in-range bounds.
Ground truth is our own engine applied to the hidden true values. These numbers measure behaviour on synthetic cases only, NOT real-world accuracy. Circularity: the ad text is rendered from a few templates, which flatters parsers (the regex parser and the templates were written together), and the engine scores itself.
Price, months are given to every method as the buyer's inputs. Simulated users answer questions with the true value.

- Model extraction (gemini-3.5-flash-lite): 0 of 48 calls failed; failures count as nothing extracted.
- Model asked directly: answered 48 of 48; unanswered count as not correct.

### Extraction

| method | field F1 | missing-term recall |
|---|---|---|
| ours | 0.968 | 98.2% |
| regex parser | 0.940 | 100.0% |
| model asked directly | 0.951 | 87.4% |

### Estimates and decisions (extraction: model)

Cost error and range width are fractions of the price. Accuracy counts "can't tell" as not correct; wrong = a definite verdict that is false. Forced-choice accuracy forces a decision from the simulated buyers' pay-now share whenever the engine says "can't tell" (point baselines and the model asked directly have no such grid). Point baselines have no range.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0642 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1863 |
| ours | 1 | 0.0537 | 16.7% | 85.4% | 0.0% | 77.1% | 0.1344 |
| missing=0 | 0 | 0.1210 | 29.2% | - | 56.2% | - | - |
| midpoint fill | 0 | 0.0593 | 72.9% | - | 18.8% | - | - |
| always ask cash price | 0 | 0.0642 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1863 |
| always ask cash price | 1 | 0.0465 | 16.7% | 79.2% | 0.0% | 83.3% | 0.1227 |
| random question order | 0 | 0.0642 | 4.2% | 72.9% | 0.0% | 83.3% | 0.1863 |
| random question order | 1 | 0.0527 | 10.4% | 79.2% | 0.0% | 81.2% | 0.1427 |
| model asked directly | 0 | 0.1604 | 37.5% | - | 58.3% | - | - |

### Questions needed for a definite verdict

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 72.9% | 2.17 | 72.9% | 100.0% |
| always ask cash price | 16.7% | 0.75 | 16.7% | 100.0% |
| random question order | 72.9% | 2.69 | 72.9% | 100.0% |

"Always ask cash price" asks that one question only. "Accuracy (all)" counts undecided cases as incorrect; "accuracy when decided" only counts the cases a method decided.

### Our ranges by whether the case has an out-of-range true value

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 23 | 100.0% | 0.1988 |
| some value outside | 25 | 68.0% | 0.1748 |

### Where a baseline beats us (averages)

- regex parser beats us on missing-term recall: 1.0000 vs 0.9820
- missing=0 beats us on decision accuracy, 0 questions: 0.2917 vs 0.0417
- midpoint fill beats us on cost error / price, 0 questions: 0.0593 vs 0.0642
- midpoint fill beats us on decision accuracy, 0 questions: 0.7292 vs 0.0417
- always ask cash price beats us on cost error / price, 1 question: 0.0465 vs 0.0537
- always ask cash price beats us on range coverage, 1 question: 0.8333 vs 0.7708
- always ask cash price beats us on range width / price, 1 question: 0.1227 vs 0.1344
- random question order beats us on cost error / price, 1 question: 0.0527 vs 0.0537
- random question order beats us on range coverage, 1 question: 0.8125 vs 0.7708
- model asked directly beats us on decision accuracy: 0.3750 vs 0.0417

### Where a baseline beats us (every case)

- always ask cash price | cost error, 1 question | 26 cases: syn-0001, syn-0005, syn-0006, syn-0009, syn-0010, syn-0012, syn-0013, syn-0014, syn-0015, syn-0016, syn-0017, syn-0018, syn-0019, syn-0020, syn-0023, syn-0024, syn-0026, syn-0028, syn-0030, syn-0032, syn-0033, syn-0034, syn-0036, syn-0038, syn-0039, syn-0042
- always ask cash price | decision, 1 question | 4 cases: syn-0012, syn-0026, syn-0030, syn-0038
- always ask cash price | questions needed | 4 cases: syn-0012, syn-0026, syn-0030, syn-0038
- always ask cash price | range coverage, 1 question | 6 cases: syn-0001, syn-0012, syn-0026, syn-0030, syn-0034, syn-0038
- always ask cash price | range width, 1 question | 27 cases: syn-0004, syn-0005, syn-0006, syn-0007, syn-0009, syn-0010, syn-0012, syn-0013, syn-0014, syn-0015, syn-0016, syn-0017, syn-0018, syn-0020, syn-0021, syn-0024, syn-0026, syn-0028, syn-0029, syn-0030, syn-0032, syn-0033, syn-0034, syn-0036, syn-0038, syn-0039, syn-0042
- midpoint fill | cost error, 0 questions | 21 cases: syn-0004, syn-0008, syn-0010, syn-0012, syn-0013, syn-0016, syn-0017, syn-0018, syn-0020, syn-0027, syn-0028, syn-0030, syn-0033, syn-0034, syn-0035, syn-0036, syn-0037, syn-0038, syn-0041, syn-0042, syn-0045
- midpoint fill | decision, 0 questions | 33 cases: syn-0003, syn-0004, syn-0005, syn-0006, syn-0007, syn-0008, syn-0010, syn-0011, syn-0012, syn-0013, syn-0016, syn-0017, syn-0018, syn-0019, syn-0020, syn-0022, syn-0023, syn-0024, syn-0025, syn-0026, syn-0027, syn-0028, syn-0034, syn-0035, syn-0036, syn-0037, syn-0038, syn-0041, syn-0042, syn-0043, syn-0044, syn-0045, syn-0046
- missing=0 | cost error, 0 questions | 9 cases: syn-0005, syn-0006, syn-0007, syn-0009, syn-0011, syn-0021, syn-0031, syn-0040, syn-0047
- missing=0 | decision, 0 questions | 12 cases: syn-0001, syn-0003, syn-0004, syn-0006, syn-0015, syn-0018, syn-0021, syn-0022, syn-0028, syn-0029, syn-0033, syn-0036
- model asked directly | cost error, 0 questions | 11 cases: syn-0005, syn-0006, syn-0007, syn-0009, syn-0011, syn-0014, syn-0021, syn-0031, syn-0037, syn-0040, syn-0047
- model asked directly | decision, 0 questions | 16 cases: syn-0003, syn-0006, syn-0008, syn-0010, syn-0011, syn-0016, syn-0018, syn-0021, syn-0025, syn-0026, syn-0028, syn-0031, syn-0037, syn-0038, syn-0043, syn-0045
- model asked directly | field errors | 5 cases: syn-0001, syn-0005, syn-0017, syn-0031, syn-0043
- random question order | cost error, 1 question | 19 cases: syn-0001, syn-0003, syn-0006, syn-0007, syn-0008, syn-0014, syn-0017, syn-0018, syn-0021, syn-0023, syn-0024, syn-0025, syn-0028, syn-0032, syn-0033, syn-0034, syn-0036, syn-0038, syn-0042
- random question order | questions needed | 3 cases: syn-0019, syn-0034, syn-0035
- random question order | range coverage, 1 question | 4 cases: syn-0001, syn-0017, syn-0034, syn-0040
- random question order | range width, 1 question | 18 cases: syn-0004, syn-0006, syn-0007, syn-0008, syn-0013, syn-0014, syn-0017, syn-0018, syn-0021, syn-0024, syn-0028, syn-0030, syn-0032, syn-0033, syn-0034, syn-0036, syn-0038, syn-0042
- regex parser | field errors | 2 cases: syn-0015, syn-0029
- regex parser | missing terms found | 2 cases: syn-0015, syn-0029

## Real offers: development set

0 of 25 slots filled and checked.
NOT RUN: no collected offers (see bench/offers/COLLECTING.md).

## Real offers: held-out set

Not read. It is only scored with the explicit --heldout flag.

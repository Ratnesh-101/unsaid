# OfferBench results

## Synthetic stress set

72 SYNTHETIC cases, seed 20261222; 22 have at least one true value outside the generator's in-range bounds.
Ground truth is our own engine applied to the hidden true values. These numbers measure behaviour on synthetic cases only, NOT real-world accuracy. Circularity: the ad text is rendered from a few templates, which flatters parsers (the regex parser and the templates were written together), and the engine scores itself.
Price, months are given to every method as the buyer's inputs. Simulated users answer questions with the true value.

- Model extraction (gemini-3.5-flash-lite): 0 of 72 calls failed; failures count as nothing extracted.
- Model asked directly: answered 72 of 72; unanswered count as not correct.

### Extraction

| method | field F1 | missing-term recall |
|---|---|---|
| ours | 0.970 | 98.3% |
| regex parser | 0.943 | 100.0% |
| model asked directly | 0.941 | 85.6% |

### Estimates and decisions (extraction: model)

Cost error and range width are fractions of the price. Accuracy counts "can't tell" as not correct; wrong = a definite verdict that is false. Forced-choice accuracy forces a decision from the simulated buyers' pay-now share whenever the engine says "can't tell" (point baselines and the model asked directly have no such grid). Point baselines have no range.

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

### Questions needed for a definite verdict

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 59.7% | 2.16 | 59.7% | 100.0% |
| always ask cash price | 13.9% | 0.80 | 13.9% | 100.0% |
| random question order | 56.9% | 2.66 | 56.9% | 100.0% |

### 95% Wilson confidence intervals

| method | metric | n | value | 95% Wilson CI |
|---|---|---|---|---|
| ours | at0 accuracy | 72 | 2.8% | 0.8%..9.6% |
| ours | at0 forced accuracy | 72 | 65.3% | 53.8%..75.2% |
| ours | at1 accuracy | 72 | 18.1% | 10.9%..28.5% |
| ours | at1 forced accuracy | 72 | 87.5% | 77.9%..93.3% |
| ours | decided | 72 | 59.7% | 48.2%..70.3% |
| ours | accuracy (all) | 72 | 59.7% | 48.2%..70.3% |
| ours | accuracy when decided | 43 | 100.0% | 91.8%..100.0% |
| missing=0 | at0 accuracy | 72 | 36.1% | 26.0%..47.6% |
| midpoint fill | at0 accuracy | 72 | 66.7% | 55.2%..76.5% |
| always ask cash price | at0 accuracy | 72 | 2.8% | 0.8%..9.6% |
| always ask cash price | at0 forced accuracy | 72 | 65.3% | 53.8%..75.2% |
| always ask cash price | at1 accuracy | 72 | 13.9% | 7.7%..23.7% |
| always ask cash price | at1 forced accuracy | 72 | 68.1% | 56.6%..77.7% |
| always ask cash price | decided | 72 | 13.9% | 7.7%..23.7% |
| always ask cash price | accuracy (all) | 72 | 13.9% | 7.7%..23.7% |
| always ask cash price | accuracy when decided | 10 | 100.0% | 72.2%..100.0% |
| random question order | at0 accuracy | 72 | 2.8% | 0.8%..9.6% |
| random question order | at0 forced accuracy | 72 | 65.3% | 53.8%..75.2% |
| random question order | at1 accuracy | 72 | 6.9% | 3.0%..15.2% |
| random question order | at1 forced accuracy | 72 | 66.7% | 55.2%..76.5% |
| random question order | decided | 72 | 56.9% | 45.4%..67.7% |
| random question order | accuracy (all) | 72 | 56.9% | 45.4%..67.7% |
| random question order | accuracy when decided | 41 | 100.0% | 91.4%..100.0% |
| model asked directly | accuracy | 72 | 31.9% | 22.3%..43.4% |
| model asked directly | wrong | 72 | 65.3% | 53.8%..75.2% |

"Always ask cash price" asks that one question only. "Accuracy (all)" counts undecided cases as incorrect; "accuracy when decided" only counts the cases a method decided.

### Our ranges by whether the case has an out-of-range true value

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 50 | 98.0% | 0.2485 |
| some value outside | 22 | 72.7% | 0.2286 |

### Where a baseline beats us (averages)

- regex parser beats us on missing-term recall: 1.0000 vs 0.9834
- missing=0 beats us on decision accuracy, 0 questions: 0.3611 vs 0.0278
- midpoint fill beats us on decision accuracy, 0 questions: 0.6667 vs 0.0278
- always ask cash price beats us on cost error / price, 1 question: 0.0482 vs 0.0484
- always ask cash price beats us on range coverage, 1 question: 0.9861 vs 0.9444
- model asked directly beats us on decision accuracy: 0.3194 vs 0.0278

### Where a baseline beats us (every case)

- always ask cash price | cost error, 1 question | 34 cases: syn-0001, syn-0005, syn-0006, syn-0009, syn-0013, syn-0014, syn-0015, syn-0017, syn-0018, syn-0019, syn-0023, syn-0029, syn-0032, syn-0033, syn-0034, syn-0035, syn-0036, syn-0037, syn-0039, syn-0048, syn-0050, syn-0051, syn-0053, syn-0055, syn-0057, syn-0059, syn-0060, syn-0064, syn-0065, syn-0067, syn-0068, syn-0069, syn-0070, syn-0071
- always ask cash price | range coverage, 1 question | 3 cases: syn-0001, syn-0029, syn-0034
- always ask cash price | range width, 1 question | 31 cases: syn-0004, syn-0005, syn-0006, syn-0007, syn-0009, syn-0013, syn-0014, syn-0015, syn-0018, syn-0021, syn-0025, syn-0028, syn-0032, syn-0033, syn-0035, syn-0036, syn-0037, syn-0048, syn-0049, syn-0050, syn-0051, syn-0053, syn-0057, syn-0060, syn-0063, syn-0064, syn-0065, syn-0067, syn-0068, syn-0070, syn-0071
- midpoint fill | cost error, 0 questions | 26 cases: syn-0004, syn-0010, syn-0012, syn-0016, syn-0017, syn-0018, syn-0020, syn-0027, syn-0028, syn-0030, syn-0034, syn-0035, syn-0036, syn-0037, syn-0038, syn-0041, syn-0042, syn-0045, syn-0050, syn-0051, syn-0054, syn-0055, syn-0058, syn-0065, syn-0066, syn-0070
- midpoint fill | decision, 0 questions | 46 cases: syn-0003, syn-0005, syn-0006, syn-0007, syn-0008, syn-0010, syn-0011, syn-0012, syn-0013, syn-0014, syn-0016, syn-0017, syn-0018, syn-0019, syn-0020, syn-0022, syn-0023, syn-0024, syn-0025, syn-0026, syn-0027, syn-0028, syn-0034, syn-0035, syn-0036, syn-0037, syn-0038, syn-0041, syn-0042, syn-0043, syn-0044, syn-0045, syn-0046, syn-0050, syn-0051, syn-0052, syn-0054, syn-0055, syn-0056, syn-0058, syn-0060, syn-0065, syn-0066, syn-0067, syn-0068, syn-0070
- missing=0 | cost error, 0 questions | 15 cases: syn-0003, syn-0005, syn-0006, syn-0007, syn-0009, syn-0011, syn-0021, syn-0031, syn-0040, syn-0047, syn-0056, syn-0063, syn-0064, syn-0068, syn-0071
- missing=0 | decision, 0 questions | 24 cases: syn-0001, syn-0003, syn-0004, syn-0006, syn-0015, syn-0018, syn-0021, syn-0022, syn-0028, syn-0029, syn-0033, syn-0036, syn-0048, syn-0050, syn-0053, syn-0056, syn-0059, syn-0061, syn-0063, syn-0064, syn-0068, syn-0069, syn-0070, syn-0071
- model asked directly | cost error, 0 questions | 16 cases: syn-0005, syn-0006, syn-0007, syn-0009, syn-0011, syn-0014, syn-0021, syn-0031, syn-0040, syn-0047, syn-0055, syn-0056, syn-0063, syn-0064, syn-0068, syn-0071
- model asked directly | decision, 0 questions | 21 cases: syn-0003, syn-0006, syn-0008, syn-0010, syn-0011, syn-0016, syn-0018, syn-0021, syn-0025, syn-0026, syn-0028, syn-0031, syn-0037, syn-0038, syn-0043, syn-0045, syn-0049, syn-0050, syn-0052, syn-0055, syn-0060
- model asked directly | field errors | 6 cases: syn-0001, syn-0005, syn-0017, syn-0031, syn-0043, syn-0069
- random question order | cost error, 1 question | 18 cases: syn-0001, syn-0006, syn-0007, syn-0018, syn-0021, syn-0023, syn-0025, syn-0029, syn-0032, syn-0033, syn-0034, syn-0036, syn-0037, syn-0048, syn-0053, syn-0060, syn-0067, syn-0068
- random question order | questions needed | 3 cases: syn-0019, syn-0034, syn-0054
- random question order | range coverage, 1 question | 3 cases: syn-0001, syn-0029, syn-0034
- random question order | range width, 1 question | 23 cases: syn-0004, syn-0006, syn-0007, syn-0013, syn-0014, syn-0018, syn-0021, syn-0025, syn-0028, syn-0032, syn-0033, syn-0035, syn-0036, syn-0037, syn-0048, syn-0049, syn-0050, syn-0051, syn-0053, syn-0060, syn-0065, syn-0067, syn-0068
- regex parser | field errors | 3 cases: syn-0015, syn-0029, syn-0057
- regex parser | missing terms found | 3 cases: syn-0015, syn-0029, syn-0057

## Real offers: development set

0 of 25 slots filled and checked.
NOT RUN: no collected offers (see bench/offers/COLLECTING.md).

## Real offers: held-out set

Not read. It is only scored with the explicit --heldout flag.

# OfferBench results

## Synthetic stress set

200 SYNTHETIC cases, seed 20261301; 50 have at least one true value outside the generator's in-range bounds.
Ground truth is our own engine applied to the hidden true values. These numbers measure behaviour on synthetic cases only, NOT real-world accuracy. Circularity: the ad text is rendered from a few templates, which flatters parsers (the regex parser and the templates were written together), and the engine scores itself.
Price, months are given to every method as the buyer's inputs. Simulated users answer questions with the true value.

- Our model extractor: NOT RUN (saved outputs for 0 of 200 cases; needs a key and --model). Downstream rows use the regex parser's extraction, so they compare missing-term handling and question choice only.
- Model asked directly: NOT RUN (needs GEMINI_API_KEY and --model).

### Extraction

| method | field F1 | missing-term recall |
|---|---|---|
| ours | not run | not run |
| regex parser | 0.951 | 100.0% |
| model asked directly | not run | not run |

### Estimates and decisions (extraction: regex parser)

Cost error and range width are fractions of the price. Accuracy counts "can't tell" as not correct; wrong = a definite verdict that is false. Forced-choice accuracy forces a decision from the simulated buyers' pay-now share whenever the engine says "can't tell" (point baselines and the model asked directly have no such grid). Point baselines have no range.

| method | questions | cost error | decision accuracy | forced-choice accuracy | wrong | range coverage | range width |
|---|---|---|---|---|---|---|---|
| ours | 0 | 0.0658 | 0.5% | 66.5% | 0.0% | 96.5% | 0.2748 |
| ours | 1 | 0.0537 | 11.5% | 78.0% | 0.0% | 96.0% | 0.2033 |
| missing=0 | 0 | 0.1170 | 41.5% | - | 46.5% | - | - |
| midpoint fill | 0 | 0.0770 | 58.0% | - | 35.0% | - | - |
| always ask cash price | 0 | 0.0658 | 0.5% | 66.5% | 0.0% | 96.5% | 0.2748 |
| always ask cash price | 1 | 0.0565 | 6.5% | 71.5% | 0.0% | 99.5% | 0.2085 |
| random question order | 0 | 0.0658 | 0.5% | 66.5% | 0.0% | 96.5% | 0.2748 |
| random question order | 1 | 0.0523 | 8.0% | 70.5% | 0.0% | 96.0% | 0.2064 |
| model asked directly | 0 | not run | not run | not run | not run | not run | not run |

### Questions needed for a definite verdict

| method | decided | mean questions when decided | accuracy (all) | accuracy when decided |
|---|---|---|---|---|
| ours | 61.0% | 2.39 | 61.0% | 100.0% |
| always ask cash price | 6.5% | 0.92 | 6.5% | 100.0% |
| random question order | 57.5% | 2.73 | 57.5% | 100.0% |

### 95% Wilson confidence intervals

| method | metric | n | value | 95% Wilson CI |
|---|---|---|---|---|
| ours | at0 accuracy | 200 | 0.5% | 0.1%..2.8% |
| ours | at0 forced accuracy | 200 | 66.5% | 59.7%..72.7% |
| ours | at1 accuracy | 200 | 11.5% | 7.8%..16.7% |
| ours | at1 forced accuracy | 200 | 78.0% | 71.8%..83.2% |
| ours | decided | 200 | 61.0% | 54.1%..67.5% |
| ours | accuracy (all) | 200 | 61.0% | 54.1%..67.5% |
| ours | accuracy when decided | 122 | 100.0% | 96.9%..100.0% |
| missing=0 | at0 accuracy | 200 | 41.5% | 34.9%..48.4% |
| midpoint fill | at0 accuracy | 200 | 58.0% | 51.1%..64.6% |
| always ask cash price | at0 accuracy | 200 | 0.5% | 0.1%..2.8% |
| always ask cash price | at0 forced accuracy | 200 | 66.5% | 59.7%..72.7% |
| always ask cash price | at1 accuracy | 200 | 6.5% | 3.8%..10.8% |
| always ask cash price | at1 forced accuracy | 200 | 71.5% | 64.9%..77.3% |
| always ask cash price | decided | 200 | 6.5% | 3.8%..10.8% |
| always ask cash price | accuracy (all) | 200 | 6.5% | 3.8%..10.8% |
| always ask cash price | accuracy when decided | 13 | 100.0% | 77.2%..100.0% |
| random question order | at0 accuracy | 200 | 0.5% | 0.1%..2.8% |
| random question order | at0 forced accuracy | 200 | 66.5% | 59.7%..72.7% |
| random question order | at1 accuracy | 200 | 8.0% | 5.0%..12.6% |
| random question order | at1 forced accuracy | 200 | 70.5% | 63.8%..76.4% |
| random question order | decided | 200 | 57.5% | 50.6%..64.1% |
| random question order | accuracy (all) | 200 | 57.5% | 50.6%..64.1% |
| random question order | accuracy when decided | 115 | 100.0% | 96.8%..100.0% |

"Always ask cash price" asks that one question only. "Accuracy (all)" counts undecided cases as incorrect; "accuracy when decided" only counts the cases a method decided.

### Our ranges by whether the case has an out-of-range true value

| cases | n | range coverage | range width |
|---|---|---|---|
| all values in range | 150 | 100.0% | 0.2584 |
| some value outside | 50 | 86.0% | 0.3241 |

### Where a baseline beats us (averages)

- missing=0 beats us on decision accuracy, 0 questions: 0.4150 vs 0.0050
- midpoint fill beats us on decision accuracy, 0 questions: 0.5800 vs 0.0050
- always ask cash price beats us on range coverage, 1 question: 0.9950 vs 0.9600
- random question order beats us on cost error / price, 1 question: 0.0523 vs 0.0537

### Where a baseline beats us (every case)

- always ask cash price | cost error, 1 question | 71 cases: syn-0005, syn-0006, syn-0007, syn-0008, syn-0009, syn-0010, syn-0011, syn-0014, syn-0018, syn-0019, syn-0023, syn-0024, syn-0025, syn-0031, syn-0032, syn-0037, syn-0038, syn-0040, syn-0043, syn-0049, syn-0050, syn-0052, syn-0057, syn-0060, syn-0062, syn-0063, syn-0067, syn-0068, syn-0075, syn-0082, syn-0083, syn-0084, syn-0087, syn-0093, syn-0094, syn-0097, syn-0102, syn-0103, syn-0110, syn-0114, syn-0115, syn-0116, syn-0117, syn-0118, syn-0123, syn-0125, syn-0128, syn-0130, syn-0131, syn-0133, syn-0135, syn-0136, syn-0137, syn-0139, syn-0141, syn-0142, syn-0145, syn-0146, syn-0152, syn-0153, syn-0165, syn-0166, syn-0168, syn-0178, syn-0179, syn-0184, syn-0187, syn-0188, syn-0191, syn-0192, syn-0193
- always ask cash price | decision, 1 question | 1 cases: syn-0130
- always ask cash price | questions needed | 1 cases: syn-0130
- always ask cash price | range coverage, 1 question | 7 cases: syn-0050, syn-0114, syn-0130, syn-0136, syn-0152, syn-0179, syn-0188
- always ask cash price | range width, 1 question | 94 cases: syn-0006, syn-0008, syn-0009, syn-0010, syn-0011, syn-0013, syn-0014, syn-0017, syn-0018, syn-0021, syn-0022, syn-0023, syn-0024, syn-0025, syn-0027, syn-0033, syn-0035, syn-0037, syn-0038, syn-0039, syn-0040, syn-0049, syn-0050, syn-0051, syn-0052, syn-0055, syn-0059, syn-0061, syn-0062, syn-0068, syn-0069, syn-0073, syn-0075, syn-0082, syn-0083, syn-0084, syn-0085, syn-0087, syn-0089, syn-0091, syn-0092, syn-0094, syn-0097, syn-0101, syn-0102, syn-0103, syn-0108, syn-0109, syn-0110, syn-0111, syn-0114, syn-0115, syn-0118, syn-0119, syn-0125, syn-0128, syn-0130, syn-0131, syn-0133, syn-0135, syn-0136, syn-0137, syn-0139, syn-0141, syn-0142, syn-0143, syn-0145, syn-0146, syn-0147, syn-0149, syn-0153, syn-0156, syn-0157, syn-0159, syn-0161, syn-0163, syn-0165, syn-0166, syn-0167, syn-0168, syn-0169, syn-0172, syn-0175, syn-0178, syn-0179, syn-0183, syn-0184, syn-0185, syn-0187, syn-0188, syn-0192, syn-0193, syn-0195, syn-0199
- midpoint fill | cost error, 0 questions | 54 cases: syn-0006, syn-0008, syn-0009, syn-0015, syn-0017, syn-0018, syn-0019, syn-0029, syn-0036, syn-0041, syn-0042, syn-0045, syn-0050, syn-0062, syn-0066, syn-0068, syn-0074, syn-0075, syn-0076, syn-0079, syn-0082, syn-0083, syn-0084, syn-0092, syn-0098, syn-0101, syn-0103, syn-0112, syn-0113, syn-0114, syn-0115, syn-0125, syn-0129, syn-0131, syn-0132, syn-0133, syn-0134, syn-0140, syn-0141, syn-0142, syn-0145, syn-0150, syn-0152, syn-0156, syn-0161, syn-0166, syn-0172, syn-0178, syn-0179, syn-0181, syn-0188, syn-0195, syn-0198, syn-0199
- midpoint fill | decision, 0 questions | 115 cases: syn-0000, syn-0004, syn-0007, syn-0009, syn-0010, syn-0011, syn-0012, syn-0014, syn-0015, syn-0017, syn-0018, syn-0019, syn-0020, syn-0021, syn-0024, syn-0026, syn-0028, syn-0029, syn-0032, syn-0033, syn-0034, syn-0035, syn-0036, syn-0037, syn-0040, syn-0041, syn-0042, syn-0044, syn-0045, syn-0046, syn-0048, syn-0050, syn-0051, syn-0052, syn-0054, syn-0055, syn-0056, syn-0057, syn-0058, syn-0059, syn-0060, syn-0062, syn-0063, syn-0067, syn-0070, syn-0072, syn-0073, syn-0074, syn-0075, syn-0076, syn-0077, syn-0078, syn-0079, syn-0080, syn-0082, syn-0083, syn-0084, syn-0086, syn-0087, syn-0088, syn-0090, syn-0092, syn-0093, syn-0094, syn-0095, syn-0097, syn-0100, syn-0101, syn-0103, syn-0106, syn-0110, syn-0112, syn-0117, syn-0120, syn-0122, syn-0123, syn-0124, syn-0125, syn-0127, syn-0129, syn-0130, syn-0131, syn-0132, syn-0133, syn-0134, syn-0138, syn-0140, syn-0141, syn-0142, syn-0143, syn-0144, syn-0145, syn-0146, syn-0148, syn-0149, syn-0150, syn-0152, syn-0159, syn-0162, syn-0164, syn-0166, syn-0168, syn-0170, syn-0171, syn-0172, syn-0175, syn-0179, syn-0180, syn-0184, syn-0185, syn-0186, syn-0191, syn-0194, syn-0195, syn-0198
- missing=0 | cost error, 0 questions | 46 cases: syn-0000, syn-0001, syn-0002, syn-0003, syn-0014, syn-0025, syn-0028, syn-0035, syn-0037, syn-0047, syn-0048, syn-0049, syn-0053, syn-0054, syn-0055, syn-0059, syn-0061, syn-0064, syn-0078, syn-0085, syn-0086, syn-0089, syn-0091, syn-0094, syn-0099, syn-0102, syn-0107, syn-0116, syn-0117, syn-0119, syn-0124, syn-0137, syn-0146, syn-0147, syn-0157, syn-0158, syn-0163, syn-0167, syn-0171, syn-0173, syn-0175, syn-0177, syn-0185, syn-0187, syn-0189, syn-0196
- missing=0 | decision, 0 questions | 82 cases: syn-0000, syn-0001, syn-0002, syn-0005, syn-0006, syn-0008, syn-0009, syn-0010, syn-0013, syn-0014, syn-0016, syn-0018, syn-0023, syn-0025, syn-0027, syn-0030, syn-0031, syn-0039, syn-0040, syn-0042, syn-0043, syn-0047, syn-0048, syn-0049, syn-0052, syn-0053, syn-0054, syn-0064, syn-0066, syn-0071, syn-0081, syn-0085, syn-0088, syn-0089, syn-0090, syn-0091, syn-0096, syn-0098, syn-0099, syn-0102, syn-0104, syn-0105, syn-0107, syn-0108, syn-0111, syn-0115, syn-0116, syn-0118, syn-0119, syn-0126, syn-0128, syn-0132, syn-0135, syn-0137, syn-0139, syn-0146, syn-0147, syn-0151, syn-0153, syn-0156, syn-0157, syn-0158, syn-0160, syn-0165, syn-0167, syn-0169, syn-0173, syn-0174, syn-0176, syn-0177, syn-0180, syn-0181, syn-0182, syn-0183, syn-0187, syn-0188, syn-0190, syn-0194, syn-0196, syn-0197, syn-0198, syn-0199
- random question order | cost error, 1 question | 63 cases: syn-0001, syn-0003, syn-0005, syn-0006, syn-0011, syn-0014, syn-0018, syn-0019, syn-0022, syn-0025, syn-0027, syn-0030, syn-0032, syn-0037, syn-0043, syn-0046, syn-0049, syn-0055, syn-0057, syn-0061, syn-0062, syn-0063, syn-0067, syn-0069, syn-0085, syn-0087, syn-0088, syn-0093, syn-0094, syn-0096, syn-0101, syn-0102, syn-0105, syn-0107, syn-0110, syn-0116, syn-0117, syn-0118, syn-0119, syn-0120, syn-0137, syn-0139, syn-0141, syn-0145, syn-0149, syn-0151, syn-0152, syn-0153, syn-0159, syn-0163, syn-0165, syn-0166, syn-0168, syn-0175, syn-0177, syn-0185, syn-0187, syn-0189, syn-0191, syn-0192, syn-0193, syn-0194, syn-0199
- random question order | decision, 1 question | 2 cases: syn-0042, syn-0162
- random question order | final decision | 2 cases: syn-0055, syn-0171
- random question order | questions needed | 16 cases: syn-0011, syn-0015, syn-0035, syn-0042, syn-0055, syn-0057, syn-0065, syn-0095, syn-0134, syn-0139, syn-0151, syn-0162, syn-0170, syn-0171, syn-0186, syn-0195
- random question order | range coverage, 1 question | 1 cases: syn-0152
- random question order | range width, 1 question | 68 cases: syn-0001, syn-0003, syn-0006, syn-0009, syn-0011, syn-0013, syn-0014, syn-0017, syn-0018, syn-0021, syn-0022, syn-0025, syn-0027, syn-0037, syn-0049, syn-0055, syn-0059, syn-0061, syn-0062, syn-0068, syn-0069, syn-0073, syn-0082, syn-0085, syn-0087, syn-0088, syn-0089, syn-0092, syn-0094, syn-0101, syn-0102, syn-0103, syn-0105, syn-0107, syn-0109, syn-0110, syn-0115, syn-0118, syn-0119, syn-0129, syn-0137, syn-0139, syn-0141, syn-0143, syn-0145, syn-0147, syn-0149, syn-0151, syn-0153, syn-0156, syn-0157, syn-0159, syn-0163, syn-0165, syn-0166, syn-0168, syn-0169, syn-0172, syn-0175, syn-0177, syn-0185, syn-0187, syn-0188, syn-0189, syn-0192, syn-0193, syn-0194, syn-0199

## Real offers: development set

0 of 25 slots filled and checked.
NOT RUN: no collected offers (see bench/offers/COLLECTING.md).

## Real offers: held-out set

Not read. It is only scored with the explicit --heldout flag.

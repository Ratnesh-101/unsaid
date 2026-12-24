# Harder wording (synthetic)

Ads are built from wordings a language model wrote without seeing any parser pattern; the truth is known by construction. This is not real-world accuracy. Price and months are left out of F1 and recall. The developer read every wording, report half included, before writing the snippet check in app/extract.py, and some of its words match only report wordings. The report rows are therefore not held out; the last table removes those words. The model tables score all three readers on the same first cases.

## report wordings, 200 cases, no model, seed 4202

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.217 | 100.0% | 0 | 0.0% | 0.0%..1.1% |
| benchmark regex parser | 0.265 | 89.7% | 150 | 28.1% | 24.5%..32.1% |

## report wordings, first 100 cases, with the model, seed 4202

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.201 | 100.0% | 0 | 0.0% | 0.0%..2.3% |
| benchmark regex parser | 0.255 | 91.6% | 77 | 29.4% | 24.2%..35.2% |
| model | 0.691 | 100.0% | 0 | 0.0% | 0.0%..1.3% |

## dev wordings, 200 cases, no model, seed 4101

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.196 | 100.0% | 1 | 0.4% | 0.1%..2.4% |
| benchmark regex parser | 0.239 | 97.3% | 75 | 18.3% | 14.9%..22.3% |

## dev wordings, first 40 cases, with the model, seed 4101

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.228 | 100.0% | 0 | 0.0% | 0.0%..8.2% |
| benchmark regex parser | 0.268 | 98.9% | 13 | 16.0% | 9.6%..25.5% |
| model | 0.692 | 100.0% | 0 | 0.0% | 0.0%..3.5% |

## report wordings, first 100 cases, without the check words that match only report wordings

| reader | cost-term F1 | missing-term recall | false stated | share of stated values that are false | 95% Wilson |
|---|---|---|---|---|---|
| no-key reader | 0.199 | 99.0% | 2 | 1.2% | 0.3%..4.4% |
| model | 0.669 | 95.1% | 10 | 3.3% | 1.8%..5.9% |


# Two-question lookahead: protocol, written before the test run

- Method under test: `two_step` in `bench/lookahead.py` (first question chosen by the error left after the best second question).
- Primary metric: forced-choice decision accuracy after two answers, 200 synthetic cases, regex extraction.
- Test seed: 90017, not used before. Run once.
- Rule: the app's picker changes only if the lookahead is better there.
- Development (seed 20261222): the lookahead was worse, 74.0% against 84.0% for the current picker. A variant that looks ahead only on ties changed no question.

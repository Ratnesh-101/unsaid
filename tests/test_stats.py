"""Tests for bench.stats.wilson and bench.stats.fmt_pct_interval."""

import pytest

from bench.stats import fmt_pct_interval, wilson


# ---------------------------------------------------------------------------
# Known values
# ---------------------------------------------------------------------------


def test_wilson_8_of_10_known_interval():
    lo, hi = wilson(8, 10)
    assert round(lo, 3) == 0.490
    assert round(hi, 3) == 0.943


def test_fmt_pct_interval_8_of_10():
    assert fmt_pct_interval(8, 10) == "49.0%..94.3%"


def test_wilson_0_of_10_lower_bound_is_zero():
    lo, hi = wilson(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(0.2775, abs=1e-3)


def test_wilson_10_of_10_upper_bound_is_one():
    lo, hi = wilson(10, 10)
    assert lo == pytest.approx(0.7225, abs=1e-3)
    assert hi == 1.0


# ---------------------------------------------------------------------------
# Degenerate inputs
# ---------------------------------------------------------------------------


def test_wilson_zero_trials_returns_none():
    assert wilson(0, 0) is None
    assert wilson(5, 0) is None


def test_fmt_pct_interval_zero_trials_is_dash():
    assert fmt_pct_interval(0, 0) == "-"


@pytest.mark.parametrize("k, n", [(0, 1), (1, 1)])
def test_wilson_single_trial_clamped_to_unit_interval(k, n):
    result = wilson(k, n)
    assert result is not None
    lo, hi = result
    assert 0.0 <= lo <= 1.0
    assert 0.0 <= hi <= 1.0
    assert lo <= hi


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "k, n",
    [(0, 1), (1, 1), (3, 5), (8, 10), (50, 100), (500, 1000), (5, 10**6)],
)
def test_wilson_symmetry(k, n):
    lo, hi = wilson(k, n)
    mirrored = wilson(n - k, n)
    assert mirrored is not None
    assert hi == pytest.approx(1.0 - mirrored[0])


def test_wilson_interval_width_shrinks_with_sample_size():
    lo_small, hi_small = wilson(50, 100)
    lo_large, hi_large = wilson(500, 1000)
    width_small = hi_small - lo_small
    width_large = hi_large - lo_large
    assert width_large < width_small
    # Both intervals stay centred near the true proportion of 0.5.
    assert (lo_small + hi_small) / 2 == pytest.approx(0.5, abs=1e-6)
    assert (lo_large + hi_large) / 2 == pytest.approx(0.5, abs=1e-6)


def test_wilson_large_n_does_not_fail():
    result = wilson(5, 10**6)
    assert result is not None
    lo, hi = result
    assert 0.0 <= lo <= hi <= 1.0

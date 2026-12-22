"""Wilson score confidence intervals for binomial proportions."""

import math

Z_95 = 1.959963984540054  # two-sided 95% standard normal quantile


def wilson(
    k: int,
    n: int,
    z: float = Z_95,
) -> tuple[float, float] | None:
    """Return the Wilson score interval for the proportion ``k / n``.

    Args:
        k: Number of successes.
        n: Number of trials; if ``n <= 0`` there is no data.
        z: Two-sided normal quantile (the default gives 95% confidence).

    Returns:
        ``(lo, hi)`` bounds clipped to ``[0.0, 1.0]``, or ``None`` when
        ``n <= 0``.
    """
    if n <= 0:
        return None
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return (max(0.0, center - half), 1.0 if k == n else min(1.0, center + half))


def fmt_pct_interval(k: int, n: int) -> str:
    """Format a Wilson interval as a percentage range for bench tables.

    Returns ``"-"`` when there is no data (``n <= 0``), otherwise a string
    like ``"49.0%..94.3%"``.
    """
    interval = wilson(k, n)
    if interval is None:
        return "-"
    lo, hi = interval
    return f"{100 * lo:.1f}%..{100 * hi:.1f}%"

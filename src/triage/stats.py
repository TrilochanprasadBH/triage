"""Statistics helpers for the triage project.

Only what the reports need. `ragkit` stage 07 carries the full argument for why these
exist; this is the same function, copied rather than imported so that each project stands
alone.
"""

from __future__ import annotations

import math


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% confidence interval for a proportion."""
    if n <= 0:
        return (0.0, 1.0)

    p = successes / n
    denominator = 1 + (z * z) / n
    centre = p + (z * z) / (2 * n)
    margin = z * math.sqrt((p * (1 - p) / n) + (z * z) / (4 * n * n))

    return (max(0.0, (centre - margin) / denominator), min(1.0, (centre + margin) / denominator))


def mcnemar_exact_p(n01: int, n10: int) -> float:
    """Two-sided exact McNemar p-value for paired pass/fail results.

    `n01` is where the first configuration passed and the second failed; `n10` is the
    reverse. Questions where both agree carry no information about which is better.
    """
    discordant = n01 + n10
    if discordant == 0:
        return 1.0
    k = max(n01, n10)
    tail = sum(math.comb(discordant, i) for i in range(k, discordant + 1)) / (2**discordant)
    return min(1.0, 2 * tail)


def cohens_kappa(labels_a: list, labels_b: list) -> float:
    """Cohen's kappa: agreement between two labellers, corrected for chance.

    Raw agreement misleads when one verdict dominates the set: a judge that accepts
    everything agrees with a 90%-positive gold set 90% of the time and knows nothing.
    Kappa subtracts the agreement expected from the marginal rates alone, so a constant
    judge scores 0 no matter how positive its corpus is.

    Both lists must be the same length. Returns 1.0 for perfect agreement, 0.0 for
    agreement at the chance level, and negative values for systematic disagreement.
    """
    n = len(labels_a)
    if n == 0 or len(labels_b) != n:
        return 0.0

    observed = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    values = set(labels_a) | set(labels_b)
    expected = sum(
        (sum(1 for x in labels_a if x == v) / n) * (sum(1 for x in labels_b if x == v) / n)
        for v in values
    )
    if expected >= 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)

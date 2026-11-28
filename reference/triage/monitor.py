"""Stage 09 reference: baseline, detection, and the promotion loop.

Three deliberately small functions. `baseline` is two-pass arithmetic. `detect` is one
comparison. `promote` is a filter over reasons. The size is the point: monitoring is
not an algorithm problem, it is a calibration problem — the difficulty lives in the
window, the threshold, and what you do when it fires, all of which the report measures
rather than asserts.
"""

from __future__ import annotations

import math

from .stream import Run


def baseline(daily_means: list[float]) -> tuple[float, float]:
    n = len(daily_means)
    if n == 0:
        return (0.0, 0.0)
    mean = sum(daily_means) / n
    if n == 1:
        return (mean, 0.0)
    variance = sum((value - mean) ** 2 for value in daily_means) / (n - 1)
    return (mean, math.sqrt(variance))


def detect(baseline_mean: float, baseline_sd: float, window: list[float], k: float = 2.0) -> list[int]:
    threshold = baseline_mean - k * baseline_sd
    return [index for index, mean in enumerate(window) if mean < threshold]


def promote(day_runs: list[Run]) -> list[str]:
    return sorted({run.ticket_id for run in day_runs if "citation" in run.reasons})

"""Stage 09 — the production loop.

Read `stages/09_monitor/README.md` first.

Stage 07 decided a release before traffic saw it. Stage 08 checked the judge the
decision was scored with. This stage is what happens after the release is live: a
stream of production tickets arrives day by day, the stage 06 rubric scores them, and
someone has to notice when quality moves — before the customers say it has.

You implement three small functions, and the measurement makes each of them argue with
a real failure mode: a threshold from noise rather than feel, a detection rule that
pages on the regression and not on the wander, and the loop that turns a confirmed
failure into a regression case for the next release.
"""

from __future__ import annotations

from .stream import Run


def baseline(daily_means: list[float]) -> tuple[float, float]:
    """Mean and sample standard deviation of the baseline window's daily means.

    Contract:
      - the spread is the sample standard deviation: divide by n - 1, not n
      - a window of one day has no spread: return its mean and 0.0
      - an empty window has neither: return (0.0, 0.0)

    The two numbers are the monitor's calibration: everything after them is a
    comparison against this window, so a window chosen badly poisons every alert.
    Five days is what the stream gives; production uses weeks, and the lesson says
    why that matters.
    """
    raise NotImplementedError("stage 09: implement baseline")


def detect(baseline_mean: float, baseline_sd: float, window: list[float], k: float = 2.0) -> list[int]:
    """Indices of the days whose mean breaches the alert threshold.

    Contract:
      - the threshold is `baseline_mean - k * baseline_sd`: it comes from the noise,
        never from feel. Stage 07 derived a tolerance from the standard error for the
        same reason; this is that rule, running online.
      - return the indices (positions in `window`) whose mean is strictly below the
        threshold, in order
      - an empty window alerts nothing

    `k` is the trade-off, and the report measures both sides of it: at 2.0 the neutral
    change pages nobody and the regression is caught on the day it ships; at 0.5 the
    neutral change pages twice, days after it shipped, and a canary that cries wolf is
    ignored within a month.
    """
    raise NotImplementedError("stage 09: implement detect")


def promote(day_runs: list[Run]) -> list[str]:
    """Ticket ids from one day whose runs failed the citation component.

    Contract:
      - a run joins the regression set when "citation" is among its reasons
      - return the ids sorted and de-duplicated
      - runs that passed contribute nothing

    This is the loop closing: the alert tells you *that* quality moved, the reasons
    tell you *what* moved, and the promoted set is what the next release gets tested
    against. Braintrust's pipeline calls the same move "confirmed production failures
    become regression cases"; here it is six lines of code and a number.
    """
    raise NotImplementedError("stage 09: implement promote")

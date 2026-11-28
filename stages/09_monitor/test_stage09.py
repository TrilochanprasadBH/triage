"""Stage 09 tests: the production loop.

    python3 stages/09_monitor/test_stage09.py
    IMPL=reference python3 stages/09_monitor/test_stage09.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMPL = os.environ.get("IMPL", "src")
sys.path.insert(0, str(ROOT / IMPL))

from triage.monitor import baseline, detect, promote  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.stream import BASELINE_DAYS, Run, build_stream, daily_means  # noqa: E402
from triage.tickets import load_tickets  # noqa: E402
from triage.versions import no_rule, reword  # noqa: E402

POLICY = ROOT / "evals" / "policy.jsonl"
TICKETS = ROOT / "evals" / "tickets.jsonl"


def streams():
    index = PolicyIndex(load_policy(POLICY))
    tickets = load_tickets(TICKETS)
    return (
        build_stream(index, tickets, reword),
        build_stream(index, tickets, no_rule),
    )


class TestBaseline(unittest.TestCase):
    def test_known_arithmetic(self):
        # mean 2, sample variance ((1-2)^2 + 0 + (3-2)^2) / 2 = 1, sd 1.
        mean, sd = baseline([1.0, 2.0, 3.0])
        self.assertAlmostEqual(mean, 2.0)
        self.assertAlmostEqual(sd, 1.0)

    def test_single_day_has_no_spread(self):
        mean, sd = baseline([8.5])
        self.assertAlmostEqual(mean, 8.5)
        self.assertEqual(sd, 0.0)

    def test_empty_window(self):
        self.assertEqual(baseline([]), (0.0, 0.0))


class TestDetect(unittest.TestCase):
    def test_returns_breaching_indices_in_order(self):
        self.assertEqual(detect(10.0, 1.0, [10.0, 7.9, 9.0, 7.5], k=2.0), [1, 3])

    def test_strict_inequality(self):
        # A mean exactly at the threshold has not breached it.
        self.assertEqual(detect(10.0, 1.0, [8.0], k=2.0), [])

    def test_empty_window_alerts_nothing(self):
        self.assertEqual(detect(10.0, 1.0, [], k=2.0), [])


class TestPromote(unittest.TestCase):
    def test_selects_citation_failures_sorted_and_unique(self):
        runs = [
            Run("t002", 7, ("citation",)),
            Run("t001", 7, ("citation",)),
            Run("t001", 7, ("citation",)),  # duplicate id, one entry
            Run("t003", 9, ()),  # passing run contributes nothing
        ]
        self.assertEqual(promote(runs), ["t001", "t002"])

    def test_empty_day(self):
        self.assertEqual(promote([]), [])


class TestAgainstTheStream(unittest.TestCase):
    """The monitor, measured against both candidates replayed as live traffic."""

    @classmethod
    def setUpClass(cls):
        cls.neutral, cls.regression = streams()
        cls.means = daily_means(cls.neutral)
        cls.mean, cls.sd = baseline(cls.means[:BASELINE_DAYS])

    def test_neutral_change_pages_nobody_at_k_2(self):
        window = self.means[BASELINE_DAYS:]
        self.assertEqual(detect(self.mean, self.sd, window, 2.0), [])

    def test_too_tight_threshold_pages_on_noise(self):
        # k set from feel instead of the noise: the neutral stream pages, and the
        # pages do not even coincide with the change. A monitor that cries wolf
        # gets ignored within a month, which is why the default is 2.
        window = self.means[BASELINE_DAYS:]
        self.assertTrue(detect(self.mean, self.sd, window, 0.5))

    def test_regression_is_caught_the_day_it_ships(self):
        window = daily_means(self.regression)[BASELINE_DAYS:]
        alerts = detect(self.mean, self.sd, window, 2.0)
        self.assertEqual(alerts[0], 0, "the alert should fire on the first post-ship day")
        self.assertEqual(len(alerts), len(window))

    def test_promoted_set_reproduces_the_failure(self):
        window = daily_means(self.regression)[BASELINE_DAYS:]
        first_alert_day = BASELINE_DAYS + detect(self.mean, self.sd, window, 2.0)[0]
        promoted = promote(self.regression[first_alert_day])
        self.assertTrue(promoted)

        production = {run.ticket_id: run.score for day in self.neutral for run in day}
        shipped = {run.ticket_id: run.score for run in self.regression[first_alert_day]}
        for ticket_id in promoted:
            self.assertLessEqual(
                shipped[ticket_id], production[ticket_id], ticket_id
            )


class TestDeterminism(unittest.TestCase):
    def test_same_stream_same_numbers(self):
        neutral_one, _ = streams()
        neutral_two, _ = streams()
        self.assertEqual(daily_means(neutral_one), daily_means(neutral_two))


if __name__ == "__main__":
    unittest.main(verbosity=2)

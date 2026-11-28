#!/usr/bin/env python3
"""Monitoring report.

    IMPL=reference python3 evals/report_monitor.py
    python3 evals/report_monitor.py

Twelve days of production, replayed twice: once with the neutral candidate live from
day 6, once with the regression. The baseline window is days 1 to 5. The monitor is
one threshold rule, and the report measures both of its failure modes.

  false alarms   days the neutral stream pages. A monitor that pages on noise trains
                 the on-call to ignore pages; the number must be 0 at the default k.
  detection      the first day the regression stream pages. The drop is large and the
                 catch should be immediate; a rule that needs a week to see a
                 two-point drop is a postmortem, not a monitor.
  promoted       the tickets the first alerted day contributes to the regression set,
                 and how many of them reproduce the failure under the shipped version.

The promoted set includes tickets that were already failing under production: the loop
surfaces old debt as well as new regressions, and the honest report says so rather
than crediting every promotion to the release.
"""

from __future__ import annotations

import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
IMPL = os.environ.get("IMPL", "src")
sys.path.insert(0, str(ROOT / IMPL))

from triage.monitor import baseline, detect, promote  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.stream import BASELINE_DAYS, build_stream, daily_means  # noqa: E402
from triage.tickets import load_tickets  # noqa: E402
from triage.versions import no_rule, reword  # noqa: E402

POLICY = ROOT / "evals" / "policy.jsonl"
TICKETS = ROOT / "evals" / "tickets.jsonl"


def main() -> int:
    index = PolicyIndex(load_policy(POLICY))
    tickets = load_tickets(TICKETS)

    neutral_days = build_stream(index, tickets, reword)
    regression_days = build_stream(index, tickets, no_rule)

    base_means = daily_means(neutral_days)[:BASELINE_DAYS]
    mean, sd = baseline(base_means)

    print()
    print(f" implementation {IMPL}")
    print(f" stream          {len(neutral_days)} days x {len(neutral_days[0])} runs, "
          f"baseline = first {BASELINE_DAYS} days")
    print(f" baseline        mean {mean:.2f}   sd {sd:.2f}   "
          f"daily means {[round(m, 2) for m in base_means]}")
    print()

    for name, days in (("reword (neutral, truth 0.00)", neutral_days),
                       ("no_rule (regression, truth -1.91)", regression_days)):
        means = daily_means(days)
        window = means[BASELINE_DAYS:]
        print(f" {name}")
        for k in (2.0, 0.5):
            alerts = detect(mean, sd, window, k)
            first = f"first alert day {BASELINE_DAYS + 1 + alerts[0]}" if alerts else "no alerts"
            print(f"   k={k:<3} threshold {mean - k * sd:5.2f}   "
                  f"alerts {len(alerts)}/{len(window)}   {first}")
        print()

    # The feedback loop, on the first alerted day of the regression stream.
    window = daily_means(regression_days)[BASELINE_DAYS:]
    alerts = detect(mean, sd, window, 2.0)
    alert_day = BASELINE_DAYS + 1 + alerts[0]
    promoted = promote(regression_days[alert_day - 1])

    # Production-equivalent scores: reword preserves the citation and the quoted rule,
    # so its per-ticket scores are the production drafter's (stage 07 measured the
    # full-run delta at exactly 0.00). The comparison below is shipped vs production.
    production_scores = {
        run.ticket_id: run.score for day in neutral_days for run in day
    }
    shipped_scores = {
        run.ticket_id: run.score for run in regression_days[alert_day - 1]
    }
    dropped = sum(
        1 for tid in promoted if shipped_scores[tid] < production_scores[tid]
    )
    pre_existing = len(promoted) - dropped

    print(f" feedback loop   first alert day {alert_day}")
    print(f"   promoted from that day   {len(promoted)} tickets: {promoted}")
    print(f"   reproduce the failure    {dropped}/{len(promoted)} dropped under the shipped version")
    print(f"   pre-existing failures    {pre_existing} were already failing under production; "
          f"the alert surfaced old debt too")
    print()
    print(" note   the baseline window is five days, and its sd is estimated from five")
    print("        points: rough. Production uses weeks. The artifact to defend is the")
    print("        rule — threshold from the noise, k at 2, promoted failures into the")
    print("        next release's regression set — not this particular draw of ticket order.")
    print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

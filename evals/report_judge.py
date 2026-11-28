#!/usr/bin/env python3
"""Judge calibration report.

    IMPL=reference python3 evals/report_judge.py
    python3 evals/report_judge.py

Two judges, 27 authored human verdicts, and the number that separates them.

  raw agreement   the fraction of cases where the judge matched the human. On a
                  queue where most drafts are fine, this number flatters any
                  judge that says yes.
  cohen's kappa   agreement corrected for the yes-rate. A constant judge scores
                  0 regardless of how positive its corpus is.

The lenient judge is the lesson's exhibit: it rejects only on compliance, which sounds
principled, and the raw agreement looks healthy, and kappa says it knows almost
nothing. Read its discordant table before reading anything else in the output.

kappa 1.00 on the calibrated rubric is fit-to-golds, not superhuman judgment: the
rubric was written from these 27 verdicts, so it reproduces them. Against real human
labels you hit the ceiling effect — Shopify's human-human agreement was kappa 0.69,
and no judge beats the humans it was calibrated on.
"""

from __future__ import annotations

import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
IMPL = os.environ.get("IMPL", "src")
sys.path.insert(0, str(ROOT / IMPL))

from triage.cases import load_cases  # noqa: E402
from triage.checks import compliance_ok  # noqa: E402
from triage.classify import classify  # noqa: E402
from triage.judge import judge, lenient_judge  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.stats import cohens_kappa, mcnemar_exact_p  # noqa: E402
from triage.tickets import Ticket, load_tickets  # noqa: E402

POLICY = ROOT / "evals" / "policy.jsonl"
TICKETS = ROOT / "evals" / "tickets.jsonl"
CASES = ROOT / "evals" / "judge_cases.jsonl"


def main() -> int:
    sections = load_policy(POLICY)
    by_id = {section.id: section for section in sections}
    index = PolicyIndex(sections)
    tickets = {t.id: t for t in load_tickets(TICKETS)}
    cases = load_cases(CASES)

    print()
    print(f" implementation {IMPL}")
    print(f" cases          {len(cases)} "
          f"({sum(1 for c in cases if c.verdict == 'accept')} accept, "
          f"{sum(1 for c in cases if c.verdict == 'reject')} reject)")
    print()

    gold = []
    lenient_accepts = []
    judge_accepts = []
    lenient_misses = []
    for case in cases:
        ticket = tickets[case.ticket_id]
        routed = Ticket(id=ticket.id, channel=ticket.channel,
                        message=ticket.message, intent=classify(ticket))
        candidates = [section for section, _ in index.search(routed, k=3)]
        draft = case.as_draft()

        gold.append(case.verdict == "accept")
        lenient = lenient_judge(routed, draft, candidates, by_id)
        verdict = judge(routed, draft, candidates, by_id)
        lenient_accepts.append(lenient.accept)
        judge_accepts.append(verdict.accept)
        if lenient.accept and case.verdict == "reject":
            lenient_misses.append((case, verdict.line))

    def report(name, accepts):
        agree = sum(int(a == g) for a, g in zip(accepts, gold))
        kappa = cohens_kappa([not a for a in accepts], [not g for g in gold])
        print(f" {name}")
        print(f"   raw agreement   {agree}/{len(cases)} = {agree/len(cases):.1%}")
        print(f"   cohen's kappa   {kappa:.2f}")
        print(f"   accepted        {sum(accepts)}/{len(cases)}   "
              f"rejected {len(accepts) - sum(accepts)}/{len(cases)}")
        print()

    report("lenient judge (compliance only)", lenient_accepts)
    report("calibrated judge", judge_accepts)

    if lenient_misses:
        print(f" the lenient judge accepted {len(lenient_misses)} drafts the humans rejected:")
        for case, line in lenient_misses:
            print(f"   {case.id}  humans said reject ({case.reason}); calibrated line: {line}")
        print()

    n01 = sum(1 for a, b, g in zip(lenient_accepts, judge_accepts, gold) if a == g and b != g)
    n10 = sum(1 for a, b, g in zip(lenient_accepts, judge_accepts, gold) if a != g and b == g)
    print(" paired, exact McNemar on the case set")
    print(f"   lenient only right {n01}, judge only right {n10}, "
          f"p = {mcnemar_exact_p(n01, n10):.3f}")
    print()
    print(" note   kappa 1.00 on the calibrated rubric is fit-to-golds: the rubric was")
    print("        written from these 27 verdicts. Shopify's human-human ceiling was")
    print("        kappa 0.69; a judge that beats its humans is being gamed, not gifted.")
    print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

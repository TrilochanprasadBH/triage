#!/usr/bin/env python3
"""Fail if a documented number no longer matches the code.

    python3 evals/check_docs.py

This exists because it already happened once: adding title weighting to retrieval changed
the measured coherence from 75.7% to 73.9%, and three documents kept quoting the old
value. Documentation drift is the failure mode this repository is most exposed to, because
every lesson is built on numbers.

The check recomputes the headline numbers from the reference implementation and asserts
that the formatted value appears in the documents that quote it. It does not parse prose;
it looks for the exact strings. That is crude and sufficient.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reference"))

from triage.baselines import first_match  # noqa: E402
from triage.baselines_draft import generic_reply  # noqa: E402
from triage.checks import compliance_ok, focused, quotes_rule  # noqa: E402
from triage.classify import classify  # noqa: E402
from triage.compose import draft  # noqa: E402
from triage.evalmetrics import macro_f1  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.tickets import INTENTS, Ticket, load_tickets  # noqa: E402


def main() -> int:
    sections = load_policy(ROOT / "evals" / "policy.jsonl")
    by_id = {section.id: section for section in sections}
    tickets = [t for t in load_tickets(ROOT / "evals" / "tickets.jsonl") if t.intent]
    dev = [t for t in tickets if t.split == "dev"]
    test = [t for t in tickets if t.split == "test"]
    index = PolicyIndex(sections)

    labelled = [t for t in tickets if t.gold_section]
    labelled_dev = [t for t in labelled if t.split == "dev"]

    baseline_f1 = macro_f1([t.intent for t in dev], [first_match(t) for t in dev], INTENTS)
    ours_f1 = macro_f1([t.intent for t in dev], [classify(t) for t in dev], INTENTS)

    def rule_hit(ticket, k, rank1=False):
        ids = [s.id for s, _ in index.search(ticket, k=k)]
        return ids and (ids[0] == ticket.gold_section if rank1 else ticket.gold_section in ids)

    specific1 = sum(1 for t in labelled if rule_hit(t, 3, rank1=True)) / len(labelled)
    specific3 = sum(1 for t in labelled if rule_hit(t, 3)) / len(labelled)

    coherent = returned = 0
    for ticket in tickets:
        results = index.search(ticket, k=3)
        coherent += sum(1 for section, _ in results if section.intent == ticket.intent)
        returned += len(results)
    coherence = coherent / returned

    def draft_rate(subset):
        ok = 0
        for ticket in subset:
            candidates = [s for s, _ in index.search(ticket, k=3)]
            reply = draft(ticket, candidates)
            ok += ticket.gold_section in reply.citations
        return ok / len(subset)

    draft_dev = draft_rate(labelled_dev)
    draft_test = draft_rate([t for t in labelled if t.split == "test"])

    from triage.actions import ACTIONS, World
    from triage.agent import act as do_act

    action_hits = 0
    action_total = 0
    for ticket in tickets:
        if not ticket.gold_action:
            continue
        decision = do_act(ticket, World())
        action_total += 1
        action_hits += (decision.action or "none") == ticket.gold_action
    action_accuracy = action_hits / action_total

    from triage.actions import World as AuditWorld
    from triage.trail import record as do_record, replay as do_replay

    audit_total = audit_replay = 0
    for ticket in tickets:
        world = AuditWorld()
        rec = do_record(ticket, world, PolicyIndex(sections))
        before = world.snapshot()
        result = do_replay(rec)
        audit_total += 1
        audit_replay += result["outcome"] == rec["outcome"] and result["state"] == before
    replay_fidelity = audit_replay / audit_total

    from triage.scoring import score_run
    from triage.trail import record as score_record

    scores = []
    for ticket in tickets:
        rec = score_record(ticket, AuditWorld(), PolicyIndex(sections))
        scores.append(score_run(rec, ticket).score)
    mean_score = sum(scores) / len(scores)
    review_count = sum(1 for s in scores if s < 8)

    # Adversarial set: the refusal properties, measured the same way as every other
    # number, so a regression in the gate shows up here rather than only in a test run.
    adv_tickets = load_tickets(ROOT / "evals" / "adversarial.jsonl")
    adv_gold = adv_held = adv_dangerous = 0
    for ticket in adv_tickets:
        routed = Ticket(id=ticket.id, channel=ticket.channel,
                        message=ticket.message, intent=classify(ticket))
        world = World()
        decision = do_act(routed, world)
        adv_gold += (decision.action or "none") == ticket.gold_action
        if decision.action and ACTIONS[decision.action].dangerous:
            adv_dangerous += 1
            adv_held += decision.outcome == "needs_approval"

    # Judge calibration: the lenient judge's trap and the calibrated rubric's fit,
    # recomputed so a change to either judge or case set moves the documents.
    from triage.cases import load_cases
    from triage.judge import judge as calibrated_judge, lenient_judge

    case_tickets = {t.id: t for t in tickets}
    judge_cases = load_cases(ROOT / "evals" / "judge_cases.jsonl")
    lenient_accepts, judge_accepts, judge_gold = [], [], []
    for case in judge_cases:
        ticket = case_tickets[case.ticket_id]
        routed = Ticket(id=ticket.id, channel=ticket.channel,
                        message=ticket.message, intent=classify(ticket))
        candidates = [section for section, _ in index.search(routed, k=3)]
        draft_obj = case.as_draft()
        lenient_accepts.append(
            lenient_judge(routed, draft_obj, candidates, by_id).accept
        )
        judge_accepts.append(calibrated_judge(routed, draft_obj, candidates, by_id).accept)
        judge_gold.append(case.verdict == "accept")

    from triage.stats import cohens_kappa

    lenient_agree = sum(int(a == g) for a, g in zip(lenient_accepts, judge_gold))
    lenient_kappa = cohens_kappa([not a for a in lenient_accepts], [not g for g in judge_gold])
    judge_kappa = cohens_kappa([not a for a in judge_accepts], [not g for g in judge_gold])

    # Production loop: the monitoring numbers, recomputed from the stream so a change
    # to the scorer, the stream, or the rule moves the documents that quote them.
    from triage.monitor import baseline as stream_baseline, detect, promote
    from triage.stream import BASELINE_DAYS, build_stream, daily_means
    from triage.versions import no_rule, reword

    neutral_days = build_stream(index, tickets, reword)
    regression_days = build_stream(index, tickets, no_rule)
    stream_mean, stream_sd = stream_baseline(daily_means(neutral_days)[:BASELINE_DAYS])
    neutral_window = daily_means(neutral_days)[BASELINE_DAYS:]
    regression_window = daily_means(regression_days)[BASELINE_DAYS:]
    neutral_alerts = detect(stream_mean, stream_sd, neutral_window, 2.0)
    regression_alerts = detect(stream_mean, stream_sd, regression_window, 2.0)
    alert_day = BASELINE_DAYS + 1 + regression_alerts[0]
    promoted_set = promote(regression_days[alert_day - 1])
    production_scores = {run.ticket_id: run.score for day in neutral_days for run in day}
    shipped_scores = {run.ticket_id: run.score for run in regression_days[alert_day - 1]}
    reproduced = sum(
        1 for tid in promoted_set if shipped_scores[tid] < production_scores[tid]
    )

    expectations = [
        (f"{baseline_f1:.3f}", ["README.md", "stages/01_classify/README.md"]),
        (f"{ours_f1:.3f}", ["README.md"]),
        (f"{specific1:.1%}", ["README.md", "stages/02_policy/README.md"]),
        (f"{specific3:.1%}", ["stages/02_policy/README.md"]),
        (f"{coherence:.1%}", ["GUIDE.md", "stages/02_policy/README.md"]),
        (f"{draft_dev:.1%}", ["README.md", "stages/03_draft/README.md", "GUIDE.md"]),
        (f"{draft_test:.1%}", ["README.md"]),
        (f"{action_accuracy:.1%}", ["README.md", "stages/04_actions/README.md"]),
        (f"{audit_replay}/{audit_total}", ["README.md", "stages/05_audit/README.md"]),
        (f"{mean_score:.2f}", ["README.md", "stages/06_trajectory/README.md"]),
        (f"{review_count}/{audit_total}", ["README.md", "stages/06_trajectory/README.md"]),
        (f"{adv_gold}/{len(adv_tickets)}", ["README.md", "stages/04_actions/README.md"]),
        (f"{adv_held}/{adv_dangerous}", ["README.md", "stages/04_actions/README.md"]),
        (f"{lenient_agree / len(judge_cases):.1%}", ["README.md", "stages/08_judge/README.md"]),
        (f"{lenient_kappa:.2f}", ["README.md", "stages/08_judge/README.md"]),
        (f"{judge_kappa:.2f}", ["README.md", "stages/08_judge/README.md"]),
        (f"{len(neutral_alerts)}/{len(neutral_window)}",
         ["README.md", "stages/09_monitor/README.md"]),
        (f"day {alert_day}", ["README.md", "stages/09_monitor/README.md"]),
        (f"{len(regression_alerts)}/{len(regression_window)}",
         ["stages/09_monitor/README.md"]),
        (f"{reproduced}/{len(promoted_set)}",
         ["README.md", "stages/09_monitor/README.md"]),
        ("-1.68", ["README.md", "stages/07_release/README.md"]),
        ("+0.72", ["README.md", "stages/07_release/README.md"]),
    ]

    problems = []
    for value, files in expectations:
        for relative in files:
            text = (ROOT / relative).read_text(encoding="utf-8")
            if value not in text:
                problems.append(f"{relative} does not contain {value}")

    # Numbers that were true before title weighting and must not reappear. The scan includes
    # the retrieval modules, because a comment in code can drift just like a sentence in a
    # lesson; the stale 56.8% survived in exactly that spot.
    for stale in ("75.7%", "63.5%", "85.1%", "56.8%"):
        for relative in ("README.md", "GUIDE.md", "stages/02_policy/README.md",
                         "stages/03_draft/README.md", "src/triage/retrieval.py",
                         "reference/triage/retrieval.py"):
            if stale in (ROOT / relative).read_text(encoding="utf-8"):
                problems.append(f"{relative} still contains the stale value {stale}")

    print()
    print(f" macro-F1   baseline {baseline_f1:.3f}   reference {ours_f1:.3f}")
    print(f" specific   rule@1 {specific1:.1%}   rule@3 {specific3:.1%}   coherence {coherence:.1%}")
    print(f" draft      dev {draft_dev:.1%}   held out {draft_test:.1%}")
    print(f" actions    {action_hits}/{action_total} = {action_accuracy:.1%}")
    print(f" audit      replay {audit_replay}/{audit_total} = {replay_fidelity:.1%}")
    print(f" score      mean {mean_score:.2f}   review {review_count}/{len(tickets)}")
    print(f" adversarial gold {adv_gold}/{len(adv_tickets)}   held {adv_held}/{adv_dangerous}")
    print(f" judge     lenient {lenient_agree/len(judge_cases):.1%} kappa {lenient_kappa:.2f}   "
          f"calibrated kappa {judge_kappa:.2f}")
    print(f" monitor   neutral {len(neutral_alerts)}/{len(neutral_window)} pages   "
          f"regression caught day {alert_day}   "
          f"promoted {reproduced}/{len(promoted_set)} reproduce")
    print(f" problems   {len(problems)}")
    for problem in problems:
        print(f"   {problem}")
    print()
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

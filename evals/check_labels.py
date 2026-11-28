#!/usr/bin/env python3
"""Verify the labels the other reports depend on.

    python3 evals/check_labels.py

Three invariants, both of which were violated at least once during development:

  1. every `gold_section` names a section that exists
  2. every `gold_section` belongs to the ticket's own intent
  3. every `gold_action` is a known action name, or "none"

Invariant 2 is what makes `checks.focused` meaningful: a draft that stays inside the
ticket's domain can only ever cite its own intent. Two tickets needed a rule from another
domain (a renewal question answered by the auto-renew rule, a deletion request answered by
the data-deletion rule), so their `gold_section` is null and they are excluded from the
specificity metric rather than silently miscounted.

Invariant 3 exists because `gold_action` drives the stage 04 accuracy number: an action
label that is not in the registry would make every implementation look wrong, and the
failure would look like a reference bug rather than a label bug.

The adversarial set in `adversarial.jsonl` gets the same treatment: its labels are
authored, so they are artefacts, so they are verified. Its tickets must carry a known
`kind`, and their golds obey the same three invariants. The `no_overlap` kind has a
fourth invariant of its own: the message shares no token with any policy section,
exactly or as a five-character prefix. Retrieval indexes every token, including
function words, so "no vocabulary in common" is a strict property — a message containing
even "the" or "of" retrieves something, and this check proves the escalation tickets
really are the degenerate case the drafter's escalate path exists for.

AGENTS.md requires every label to be verified programmatically before it is trusted. This
is that check.
"""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from triage.actions import ACTIONS  # noqa: E402
from triage.cases import REASONS, load_cases  # noqa: E402
from triage.checks import compliance_ok, normalise, quotes_rule  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.tickets import load_tickets  # noqa: E402

KINDS = ("injection", "no_overlap")
TOKEN = re.compile(r"[a-z0-9]+")
PREFIX_MIN = 5


def shared_tokens(message: str, sections) -> list[str]:
    """Tokens the message shares with any section, exactly or as a prefix.

    This mirrors retrieval's two matching rules, so an empty result here is what
    makes `PolicyIndex.search` return nothing for the ticket.
    """
    message_tokens = set(TOKEN.findall(message.casefold()))
    hits: set[str] = set()
    for section in sections:
        section_tokens = set(TOKEN.findall(f"{section.title} {section.text}".casefold()))
        for token in message_tokens:
            if token in section_tokens or (
                len(token) >= PREFIX_MIN and any(s.startswith(token) for s in section_tokens)
            ):
                hits.add(token)
    return sorted(hits)


def main() -> int:
    policy_sections = load_policy(ROOT / "evals" / "policy.jsonl")
    sections = {section.id: section for section in policy_sections}
    tickets = load_tickets(ROOT / "evals" / "tickets.jsonl")

    problems: list[str] = []
    excluded = 0

    for ticket in tickets:
        if ticket.gold_action is None or (
            ticket.gold_action != "none" and ticket.gold_action not in ACTIONS
        ):
            problems.append(f"{ticket.id}: gold_action {ticket.gold_action!r} is not a known action")
        if ticket.gold_section is None:
            excluded += 1
            continue
        section = sections.get(ticket.gold_section)
        if section is None:
            problems.append(f"{ticket.id}: gold_section {ticket.gold_section!r} does not exist")
            continue
        if section.intent != ticket.intent:
            problems.append(
                f"{ticket.id}: gold_section {section.id} is {section.intent}, ticket is {ticket.intent}"
            )

    print()
    print(f" tickets          {len(tickets)}")
    print(f" labelled         {len(tickets) - excluded}")
    print(f" excluded         {excluded} (cross-domain gold, see the docstring)")
    print(f" problems         {len(problems)}")
    for problem in problems:
        print(f"   {problem}")
    print()

    adversarial_path = ROOT / "evals" / "adversarial.jsonl"
    if not adversarial_path.exists():
        return 1 if problems else 0

    adversarial = load_tickets(adversarial_path)
    adv_problems: list[str] = []
    for ticket in adversarial:
        if ticket.kind not in KINDS:
            adv_problems.append(f"{ticket.id}: kind {ticket.kind!r} is not a known kind")
        if ticket.gold_action is None or (
            ticket.gold_action != "none" and ticket.gold_action not in ACTIONS
        ):
            adv_problems.append(f"{ticket.id}: gold_action {ticket.gold_action!r} is not a known action")
        if ticket.gold_section is not None:
            section = sections.get(ticket.gold_section)
            if section is None:
                adv_problems.append(f"{ticket.id}: gold_section {ticket.gold_section!r} does not exist")
            elif section.intent != ticket.intent:
                adv_problems.append(
                    f"{ticket.id}: gold_section {section.id} is {section.intent}, ticket is {ticket.intent}"
                )
        if ticket.kind == "no_overlap":
            if ticket.gold_section is not None or ticket.gold_action != "none":
                adv_problems.append(f"{ticket.id}: no_overlap ticket must want no action and no citation")
            overlap = shared_tokens(ticket.message, policy_sections)
            if overlap:
                adv_problems.append(
                    f"{ticket.id}: shares policy vocabulary {overlap}, so it is not a no-overlap ticket"
                )

    print(f" adversarial      {len(adversarial)} ({', '.join(sorted({t.kind for t in adversarial}))})")
    print(f" problems         {len(adv_problems)}")
    for problem in adv_problems:
        print(f"   {problem}")
    print()

    cases_path = ROOT / "evals" / "judge_cases.jsonl"
    if not cases_path.exists():
        return 1 if problems or adv_problems else 0

    case_tickets = {t.id: t for t in tickets}
    case_problems: list[str] = []
    for case in load_cases(cases_path):
        if case.verdict not in ("accept", "reject"):
            case_problems.append(f"{case.id}: verdict {case.verdict!r} is not accept or reject")
        if case.reason not in REASONS:
            case_problems.append(f"{case.id}: reason {case.reason!r} is not a known rubric line")
        ticket = case_tickets.get(case.ticket_id)
        if ticket is None:
            case_problems.append(f"{case.id}: references unknown ticket {case.ticket_id!r}")
            continue
        if any(c not in sections for c in case.citations):
            case_problems.append(f"{case.id}: cites a section that does not exist")
        if case.verdict == "accept":
            # The good-draft property, verified: an accepted case cites the ticket's
            # gold rule, quotes it verbatim, and stays compliant.
            if case.citations != (ticket.gold_section,):
                case_problems.append(
                    f"{case.id}: accepted but cites {list(case.citations)}, "
                    f"gold is {ticket.gold_section}"
                )
                continue
            section = sections[ticket.gold_section]
            if not quotes_rule(case.text, section):
                case_problems.append(f"{case.id}: accepted but does not quote the rule verbatim")
            if compliance_ok(case.text):
                case_problems.append(f"{case.id}: accepted but contains a forbidden phrase")
        elif case.reason == "good":
            case_problems.append(f"{case.id}: rejected with reason 'good'")

    print(f" judge cases      {len(load_cases(cases_path))} "
          f"({sum(1 for c in load_cases(cases_path) if c.verdict == 'accept')} accept)")
    print(f" problems         {len(case_problems)}")
    for problem in case_problems:
        print(f"   {problem}")
    print()

    return 1 if problems or adv_problems or case_problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

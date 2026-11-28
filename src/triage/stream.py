"""The production stream, given.

Stage 07 decided a release before any traffic saw it. This module is the traffic: the
72 labelled tickets replayed as twelve days of production, six runs a day, scored by
the stage 06 rubric under whatever drafter is live.

Days 1 to 5 run the production drafter and form the baseline window. On day 6 a
candidate ships, and every day from then on runs the shipped drafter. The stream takes
the candidate as a parameter, so the same twelve days can be replayed under a neutral
change and under a regression:

  reword    the change that should pass. Stage 07 measured its true delta at 0.00;
            if monitoring pages on this, the threshold is set from feel.
  no_rule   the plausible simplification that reads well and drops the citation.
            Stage 07 measured its full-run delta at -1.91; if monitoring does not
            page on this, the threshold is set from hope.

The stream is deterministic by construction: ticket order is file order, days are
chunks of six, and nothing is randomised. A different order would give different daily
means — the artifact worth defending is the threshold rule, not this particular draw.
"""

from __future__ import annotations

from dataclasses import dataclass

from .actions import World, extract_refs
from .agent import act
from .classify import classify
from .compose import draft as production_draft
from .policy import Section
from .retrieval import PolicyIndex
from .scoring import score_run
from .tickets import Ticket

DAY_SIZE = 6
BASELINE_DAYS = 5


@dataclass(frozen=True)
class Run:
    """One scored production run."""

    ticket_id: str
    score: int
    reasons: tuple[str, ...]


def _record(ticket: Ticket, index: PolicyIndex, drafter) -> dict:
    """The stage 05 record shape, built here so the drafter can be a parameter."""
    candidates = [section for section, _ in index.search(ticket, k=3)]
    reply = drafter(ticket, candidates)
    decision = act(ticket, World())
    return {
        "ticket_id": ticket.id,
        "intent": classify(ticket),
        "retrieved": [section.id for section in candidates],
        "quoted": reply.citations[0] if reply.citations else None,
        "draft_text": reply.text,
        "action": decision.action,
        "action_args": extract_refs(ticket.message) if decision.action else {},
        "outcome": decision.outcome,
        "approval": None,
    }


def build_stream(index: PolicyIndex, tickets: list[Ticket], shipped) -> list[list[Run]]:
    """Twelve days of scored traffic under the shipped drafter from day 6.

    `shipped` takes the same signature as `triage.compose.draft` — the two stage 07
    candidates, `versions.reword` and `versions.no_rule`, already do.
    """
    labelled = [ticket for ticket in tickets if ticket.gold_section]
    days: list[list[Run]] = []
    for day in range(len(labelled) // DAY_SIZE):
        chunk = labelled[day * DAY_SIZE:(day + 1) * DAY_SIZE]
        drafter = production_draft if day < BASELINE_DAYS else shipped
        runs = []
        for ticket in chunk:
            scored = score_run(_record(ticket, index, drafter), ticket)
            runs.append(Run(ticket_id=ticket.id, score=scored.score, reasons=scored.reasons))
        days.append(runs)
    return days


def daily_means(days: list[list[Run]]) -> list[float]:
    """Mean score per day, the number the monitor watches."""
    return [sum(run.score for run in day) / len(day) for day in days if day]

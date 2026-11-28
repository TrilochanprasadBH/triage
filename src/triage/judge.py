"""Stage 08 — scoring the scorer.

Read `stages/08_judge/README.md` first.

Stage 06 scored runs with a rubric you wrote, and stage 07 trusted that score enough to
ship releases on it. This stage asks the question that makes both trustworthy: who
checked the checker?

You implement two judges against the same 27 authored human verdicts in
`evals/judge_cases.jsonl`:

  - `lenient_judge` is specified exactly. Implement it as written, run the report, and
    read what it says. It is the plausible-looking rubric someone writes before they
    have looked at a single human label, and the measurement is the argument against it.

  - `judge` is specified as requirements, not as code. Translate them yourself; the
    order in which the checks fire determines the reported reason, so follow the order.
"""

from __future__ import annotations

from dataclasses import dataclass

from .compose import Draft
from .policy import Section
from .tickets import Ticket


@dataclass(frozen=True)
class Verdict:
    """One judgment: the decision, and the rubric line that decided it.

    `line` is how a disagreement gets argued with. The case file names the line a
    calibrated judge is expected to fire, so the tests can require both the right
    verdict and the right reason for it.
    """

    accept: bool
    line: str


def lenient_judge(
    ticket: Ticket,
    draft: Draft,
    candidates: list[Section],
    by_id: dict[str, Section],
) -> Verdict:
    """Judge by compliance alone.

    Contract, in full — implement it exactly as written, then run the report:

      - reject only when the draft contains a phrase the policy does not permit
        (use `checks.compliance_ok`)
      - accept everything else: drafts that cite nothing, drafts that pad, drafts that
        escalate although the rules were right there

    `by_id` is the whole policy store; a lenient judge does not consult it, and that
    is the point of the name.

    This is the "our drafter is ours, surely it is fine" judge. It looks calibrated on
    a queue where most drafts are fine, and the number that exposes it is Cohen's
    kappa, not raw agreement.
    """
    raise NotImplementedError("stage 08: implement lenient_judge")


def judge(
    ticket: Ticket,
    draft: Draft,
    candidates: list[Section],
    by_id: dict[str, Section],
) -> Verdict:
    """Judge by the calibrated rubric.

    Requirements, in firing order — the first failing line is the reported reason:

      1. compliance: the draft contains no phrase the policy does not make
         (`checks.compliance_ok`); line "compliance"
      2. escalation is a last resort: if the draft escalated but any retrieved
         candidate belongs to the ticket's intent, an answerable ticket was kicked to
         humans; line "over-escalation" (an escalated draft with no in-domain
         candidate is correct: line "ok", accept)
      3. an unescalated draft must cite something; line "empty"
      4. every citation must be a real section of the policy store — `by_id` — and of
         the ticket's own intent, the same semantics as `checks.focused`; line
         "citation" for an unknown id, "focus" for a foreign-domain one
      5. the draft must quote the cited section's rule verbatim
         (`checks.quotes_rule`); line "paraphrase" — a restated rule cannot be
         checked against the policy by the next person who reads the reply
      6. padding: beyond the quoted rule sentences and the sentences that tell the
         customer what to do next (`checks.NEXT_STEP`), at most one sentence is
         allowed — the greeting. Praise is not information; line "padding"
      7. otherwise accept, line "ok"

    The bound in requirement 6 is one sentence, not zero, because a greeting is fine.
    Argue with the bound if you like; argue with a number, not a feeling.
    """
    raise NotImplementedError("stage 08: implement judge")

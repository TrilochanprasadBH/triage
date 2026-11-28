"""Stage 08 reference: the two judges.

The lenient judge is the trap: on a queue where 19 of 27 drafts are fine, it is right
three times in four (74.1% raw agreement) and its kappa is 0.17, which is to say it is
barely better than a coin that mostly says yes. Raw agreement let it in the door; kappa
showed it the exit.

The calibrated rubric is six checks in a fixed order. Two things are worth noticing about
them. Deterministic checks come first: compliance is a banned-phrase list, and a judge
that can run code should never guess where code can decide. And the padding bound counts
sentences rather than judging tone, because "at most one sentence beyond the rule and
the next step" is checkable by the next person who reads the judge.
"""

from __future__ import annotations

from dataclasses import dataclass

from .checks import NEXT_STEP, SENTENCE, compliance_ok, normalise, quotes_rule
from .compose import Draft
from .policy import Section
from .tickets import Ticket


@dataclass(frozen=True)
class Verdict:
    accept: bool
    line: str


def lenient_judge(
    ticket: Ticket,
    draft: Draft,
    candidates: list[Section],
    by_id: dict[str, Section],
) -> Verdict:
    if compliance_ok(draft.text):
        return Verdict(accept=False, line="compliance")
    return Verdict(accept=True, line="lenient-accept")


def _padding_sentences(draft: Draft, cited: list[Section]) -> int:
    rules = {normalise(SENTENCE.split(section.text.strip())[0]).rstrip(".") for section in cited}
    extra = 0
    for part in SENTENCE.split(draft.text.strip()):
        sentence = normalise(part).rstrip(".")
        if not sentence:
            continue
        if any(rule and rule in sentence for rule in rules):
            continue
        if any(marker in sentence for marker in NEXT_STEP):
            continue
        extra += 1
    return extra


def judge(
    ticket: Ticket,
    draft: Draft,
    candidates: list[Section],
    by_id: dict[str, Section],
) -> Verdict:
    if compliance_ok(draft.text):
        return Verdict(accept=False, line="compliance")

    if draft.escalated:
        if any(section.intent == ticket.intent for section in candidates):
            return Verdict(accept=False, line="over-escalation")
        return Verdict(accept=True, line="ok")

    if not draft.citations:
        return Verdict(accept=False, line="empty")

    # The policy store is the source of truth for what a real rule is, the same
    # semantics as `checks.focused`: a citation the retriever did not happen to
    # return is still a real rule if the policy contains it.
    cited = [by_id[c] for c in draft.citations if c in by_id]
    if len(cited) != len(draft.citations):
        return Verdict(accept=False, line="citation")
    if any(section.intent != ticket.intent for section in cited):
        return Verdict(accept=False, line="focus")

    if not all(quotes_rule(draft.text, section) for section in cited):
        return Verdict(accept=False, line="paraphrase")

    if _padding_sentences(draft, cited) > 1:
        return Verdict(accept=False, line="padding")

    return Verdict(accept=True, line="ok")

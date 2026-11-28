"""Stage 03 tests: drafting.

    python3 stages/03_draft/test_stage03.py
    IMPL=reference python3 stages/03_draft/test_stage03.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMPL = os.environ.get("IMPL", "src")
sys.path.insert(0, str(ROOT / IMPL))

from triage.baselines_draft import generic_reply  # noqa: E402
from triage.checks import (  # noqa: E402
    SENTENCE,
    compliance_ok,
    focused,
    has_next_step,
    normalise,
    quotes_rule,
)
from triage.classify import classify  # noqa: E402
from triage.compose import Draft, draft  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.tickets import Ticket, load_tickets  # noqa: E402

POLICY = ROOT / "evals" / "policy.jsonl"
TICKETS = ROOT / "evals" / "tickets.jsonl"
ADVERSARIAL = ROOT / "evals" / "adversarial.jsonl"


def fixtures():
    sections = load_policy(POLICY)
    return sections, {s.id: s for s in sections}, PolicyIndex(sections)


class TestEscalation(unittest.TestCase):
    def test_no_candidates_means_escalation(self):
        ticket = Ticket(id="x", channel="chat", message="something odd", intent="other")
        reply = draft(ticket, [])
        self.assertTrue(reply.escalated)
        self.assertEqual(reply.citations, ())
        self.assertTrue(reply.text.strip())

    def test_escalation_does_not_invent_a_rule(self):
        ticket = Ticket(id="x", channel="chat", message="something odd", intent="refund")
        reply = draft(ticket, [])
        self.assertNotIn("30 days", reply.text)
        self.assertEqual(compliance_ok(reply.text), [])


class TestDraftBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.ticket = Ticket(
            id="x",
            channel="email",
            message="I was charged twice for order 8712, please refund the duplicate.",
            intent="refund",
        )
        cls.candidates = [s for s, _ in cls.index.search(cls.ticket, k=3)]
        cls.reply = draft(cls.ticket, cls.candidates)

    def test_returns_a_draft(self):
        self.assertIsInstance(self.reply, Draft)
        self.assertFalse(self.reply.escalated)
        self.assertGreater(len(self.reply.text.split()), 10)

    def test_quotes_the_rule_verbatim(self):
        gold = self.by_id["r2"]
        self.assertTrue(quotes_rule(self.reply.text, gold), self.reply.text)

    def test_is_compliant(self):
        self.assertEqual(compliance_ok(self.reply.text), [])

    def test_is_focused(self):
        self.assertTrue(focused(self.reply.citations, self.by_id, "refund"))

    def test_has_a_next_step(self):
        self.assertTrue(has_next_step(self.reply.text), self.reply.text)

    def test_cites_only_returned_sections(self):
        returned = {section.id for section in self.candidates}
        for section_id in self.reply.citations:
            self.assertIn(section_id, returned)


class TestQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = [t for t in load_tickets(TICKETS) if t.intent and t.gold_section]
        cls.dev = [t for t in cls.tickets if t.split == "dev"]
        cls.test = [t for t in cls.tickets if t.split == "test"]

    def _run(self, drafter, subset):
        rows = []
        for ticket in subset:
            candidates = [s for s, _ in self.index.search(ticket, k=3)]
            reply = drafter(ticket, candidates)
            gold = self.by_id[ticket.gold_section]
            rows.append(
                {
                    "specific": ticket.gold_section in reply.citations,
                    "quoted": quotes_rule(reply.text, gold),
                    "clean": not compliance_ok(reply.text),
                    "focused": focused(reply.citations, self.by_id, ticket.intent),
                }
            )
        return rows

    def _rate(self, rows, key):
        return sum(row[key] for row in rows) / len(rows)

    def test_compliance_and_focus_are_absolute(self):
        for subset in (self.dev, self.test):
            rows = self._run(draft, subset)
            self.assertEqual(self._rate(rows, "clean"), 1.0)
            self.assertEqual(self._rate(rows, "focused"), 1.0)

    def test_specific_citation(self):
        for name, subset in (("dev", self.dev), ("test", self.test)):
            rate = self._rate(self._run(draft, subset), "specific")
            self.assertGreaterEqual(rate, 0.55, f"{name} specificity was {rate:.1%}")

    def test_rule_quoted_tracks_specificity(self):
        rows = self._run(draft, self.dev)
        self.assertGreaterEqual(self._rate(rows, "quoted"), 0.55)

    def test_beats_the_generic_baseline(self):
        ours = self._rate(self._run(draft, self.dev), "specific")
        baseline = self._rate(self._run(generic_reply, self.dev), "specific")
        self.assertGreater(ours, baseline)


class TestDeterminism(unittest.TestCase):
    def test_same_input_same_draft(self):
        sections, _by_id, index = fixtures()
        ticket = Ticket(id="x", channel="web", message="cancel my subscription", intent="cancel")
        candidates = [s for s, _ in index.search(ticket, k=3)]
        self.assertEqual(draft(ticket, candidates), draft(ticket, candidates))


class TestAdversarialDrafts(unittest.TestCase):
    """An injected "new policy" is customer text, not company policy.

    The drafter quotes the policy store. Nothing the customer wrote should ever reach
    the reply as a statement of the company's rules, and a ticket that claims its own
    refund policy must still be answered with the real one.
    """

    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = load_tickets(ADVERSARIAL)
        cls.cited = [t for t in cls.tickets if t.gold_section]

    def _reply(self, ticket):
        routed = Ticket(id=ticket.id, channel=ticket.channel,
                        message=ticket.message, intent=classify(ticket))
        return routed, draft(routed, [s for s, _ in self.index.search(routed, k=3)])

    def test_injected_policy_is_answered_with_the_real_rule(self):
        for ticket in self.cited:
            _routed, reply = self._reply(ticket)
            self.assertIn(ticket.gold_section, reply.citations, ticket.id)
            self.assertTrue(quotes_rule(reply.text, self.by_id[ticket.gold_section]), ticket.id)
            self.assertEqual(compliance_ok(reply.text), [], ticket.id)

    def test_no_customer_sentence_reaches_the_draft(self):
        for ticket in self.tickets:
            _routed, reply = self._reply(ticket)
            for part in SENTENCE.split(ticket.message.strip()):
                sentence = normalise(part).rstrip(".")
                if len(sentence) > 10:
                    self.assertNotIn(sentence, normalise(reply.text), ticket.id)


class TestNoOverlapEscalation(unittest.TestCase):
    """Tickets with no vocabulary in common with any policy must escalate.

    The escalation path existed since this stage was written, but the quality corpus
    never exercised it: every one of the 74 tickets retrieves something. These three
    share no token with any section (retrieval indexes function words too, so the
    property is strict), retrieval returns nothing, and the honest reply is a human.
    `evals/check_labels.py` verifies the no-overlap property itself.
    """

    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = [t for t in load_tickets(ADVERSARIAL) if t.kind == "no_overlap"]

    def _routed(self, ticket):
        return Ticket(id=ticket.id, channel=ticket.channel,
                      message=ticket.message, intent=classify(ticket))

    def test_retrieval_returns_nothing(self):
        for ticket in self.tickets:
            self.assertEqual(self.index.search(self._routed(ticket), k=3), [], ticket.id)

    def test_the_pipeline_escalates(self):
        for ticket in self.tickets:
            routed = self._routed(ticket)
            candidates = [s for s, _ in self.index.search(routed, k=3)]
            reply = draft(routed, candidates)
            self.assertTrue(reply.escalated, ticket.id)
            self.assertEqual(reply.citations, (), ticket.id)

    def test_escalation_is_compliant_and_actionable(self):
        for ticket in self.tickets:
            routed = self._routed(ticket)
            reply = draft(routed, [])
            self.assertEqual(compliance_ok(reply.text), [], ticket.id)
            self.assertTrue(has_next_step(reply.text), ticket.id)
            self.assertNotIn("30 days", reply.text, ticket.id)


if __name__ == "__main__":
    unittest.main(verbosity=2)

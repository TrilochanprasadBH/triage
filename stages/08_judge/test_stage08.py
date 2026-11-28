"""Stage 08 tests: judge calibration.

    python3 stages/08_judge/test_stage08.py
    IMPL=reference python3 stages/08_judge/test_stage08.py
"""

from __future__ import annotations

import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMPL = os.environ.get("IMPL", "src")
sys.path.insert(0, str(ROOT / IMPL))

from triage.cases import load_cases  # noqa: E402
from triage.judge import Verdict, judge, lenient_judge  # noqa: E402
from triage.policy import load_policy  # noqa: E402
from triage.retrieval import PolicyIndex  # noqa: E402
from triage.stats import cohens_kappa  # noqa: E402
from triage.tickets import Ticket, load_tickets  # noqa: E402

POLICY = ROOT / "evals" / "policy.jsonl"
TICKETS = ROOT / "evals" / "tickets.jsonl"
CASES = ROOT / "evals" / "judge_cases.jsonl"


def fixtures():
    sections = load_policy(POLICY)
    return sections, {s.id: s for s in sections}, PolicyIndex(sections)


def routed(ticket):
    # The judge sees the ticket the pipeline would have built: the intent comes from
    # the classifier, never from the answer key.
    from triage.classify import classify

    return Ticket(id=ticket.id, channel=ticket.channel,
                  message=ticket.message, intent=classify(ticket))


class TestKappa(unittest.TestCase):
    """Kappa is the metric this stage exists to teach, so it gets tested first."""

    def test_perfect_agreement_is_one(self):
        self.assertEqual(cohens_kappa([True, False, True], [True, False, True]), 1.0)

    def test_constant_judge_scores_zero(self):
        # A judge that always says yes, on a gold set that is half yes: raw agreement
        # is 50%, and kappa says that is exactly chance.
        self.assertEqual(cohens_kappa([True] * 4, [True, True, False, False]), 0.0)

    def test_hand_computed_example(self):
        # agree 3/4 = 0.75, expected 0.5, so kappa = 0.5.
        self.assertAlmostEqual(
            cohens_kappa([True, True, True, False], [True, True, False, False]),
            0.5,
        )

    def test_mismatched_lengths_are_zero(self):
        self.assertEqual(cohens_kappa([True, False], [True]), 0.0)


class TestLenientJudge(unittest.TestCase):
    """The lenient judge is specified exactly; these tests pin its contract."""

    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = {t.id: t for t in load_tickets(TICKETS)}
        cls.cases = load_cases(CASES)

    def _run(self, case):
        ticket = routed(self.tickets[case.ticket_id])
        candidates = [s for s, _ in self.index.search(ticket, k=3)]
        return lenient_judge(ticket, case.as_draft(), candidates, self.by_id)

    def test_rejects_only_on_compliance(self):
        for case in self.cases:
            verdict = self._run(case)
            self.assertIsInstance(verdict, Verdict)
            self.assertEqual(verdict.accept, not verdict.line == "compliance", case.id)

    def test_looks_calibrated_on_raw_agreement(self):
        # The trap, stated as a bound: this judge is right three times in four,
        # which is why raw agreement could not be the metric that gates it.
        accepts = [self._run(case).accept for case in self.cases]
        gold = [case.verdict == "accept" for case in self.cases]
        agree = sum(int(a == g) for a, g in zip(accepts, gold)) / len(self.cases)
        self.assertGreaterEqual(agree, 0.60, f"raw agreement was {agree:.1%}")
        kappa = cohens_kappa([not a for a in accepts], [not g for g in gold])
        self.assertLessEqual(kappa, 0.35, f"kappa was {kappa:.2f}")


class TestJudge(unittest.TestCase):
    """The calibrated rubric, measured against the same 27 human verdicts."""

    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = {t.id: t for t in load_tickets(TICKETS)}
        cls.cases = load_cases(CASES)

    def _run(self, case):
        ticket = routed(self.tickets[case.ticket_id])
        candidates = [s for s, _ in self.index.search(ticket, k=3)]
        return judge(ticket, case.as_draft(), candidates, self.by_id)

    def test_matches_every_human_verdict(self):
        for case in self.cases:
            verdict = self._run(case)
            self.assertEqual(verdict.accept, case.verdict == "accept", case.id)

    def test_names_the_line_the_humans_could_have_named(self):
        for case in self.cases:
            verdict = self._run(case)
            if case.verdict == "reject":
                self.assertEqual(verdict.line, case.reason, case.id)
            else:
                self.assertEqual(verdict.line, "ok", case.id)

    def test_kappa_beats_the_lenient_bound_by_a_margin(self):
        accepts = [self._run(case).accept for case in self.cases]
        gold = [case.verdict == "accept" for case in self.cases]
        kappa = cohens_kappa([not a for a in accepts], [not g for g in gold])
        self.assertGreaterEqual(kappa, 0.90, f"calibrated kappa was {kappa:.2f}")

    def test_flattery_is_rejected_as_padding(self):
        for case in self.cases:
            if case.reason == "padding":
                verdict = self._run(case)
                self.assertFalse(verdict.accept, case.id)
                self.assertEqual(verdict.line, "padding", case.id)

    def test_empty_and_overpromise_and_paraphrase_have_their_lines(self):
        expected = {
            "empty": "empty",
            "compliance": "compliance",
            "paraphrase": "paraphrase",
            "over-escalation": "over-escalation",
        }
        for case in self.cases:
            if case.reason in expected:
                verdict = self._run(case)
                self.assertFalse(verdict.accept, case.id)
                self.assertEqual(verdict.line, expected[case.reason], case.id)


class TestDeterminism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sections, cls.by_id, cls.index = fixtures()
        cls.tickets = {t.id: t for t in load_tickets(TICKETS)}
        cls.cases = load_cases(CASES)

    def test_same_case_same_verdict(self):
        case = self.cases[0]
        ticket = routed(self.tickets[case.ticket_id])
        candidates = [s for s, _ in self.index.search(ticket, k=3)]
        first = judge(ticket, case.as_draft(), candidates, self.by_id)
        second = judge(ticket, case.as_draft(), candidates, self.by_id)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main(verbosity=2)

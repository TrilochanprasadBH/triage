"""Judge cases, given.

A case is a draft reply, the ticket it answers, and the verdict a human gave it. The
drafts are authored, not generated: the exercise is about calibrating a judge against
human judgment, so the judgment has to be fixed and auditable before the judge exists.

The `reason` field names the rubric line a calibrated judge is expected to fire for a
rejected case (or "good" for an accepted one). It is part of the executable
specification: `evals/check_labels.py` verifies that accepted cases really do satisfy
the good-draft property, and the stage 08 tests verify that a correct judge fires the
authored reason for every case.
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass

REASONS = (
    "good",
    "compliance",
    "padding",
    "empty",
    "over-escalation",
    "paraphrase",
    "citation",
    "focus",
)


@dataclass(frozen=True)
class Case:
    id: str
    ticket_id: str
    text: str
    citations: tuple[str, ...]
    escalated: bool
    verdict: str
    reason: str

    def as_draft(self):
        """Reconstruct the case as the Draft object the judge functions take."""
        from .compose import Draft

        return Draft(text=self.text, citations=self.citations, escalated=self.escalated)


def load_cases(path: pathlib.Path) -> list[Case]:
    rows = [
        json.loads(line)
        for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [
        Case(
            id=row["id"],
            ticket_id=row["ticket"],
            text=row["text"],
            citations=tuple(row.get("citations", [])),
            escalated=bool(row.get("escalated", False)),
            verdict=row["verdict"],
            reason=row["reason"],
        )
        for row in rows
    ]

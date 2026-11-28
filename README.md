# triage

A support agent that reads a customer message, routes it to the right policy, drafts a
reply, and decides what it is allowed to do without a human.

This repository is a **course and a product at the same time**. You build it in nine
stages; all nine are complete. When all nine exist you have a running service with an
approval gate, an audit trail, a trajectory eval that scores whole agent runs rather
than final answers, an adversarial set it refuses by structure, a calibrated judge that
scores the scorer, and a monitor that tells a regression from a Tuesday.

---

## What it does

```
message  ->  intent  ->  policy passages  ->  draft reply
         ->  proposed actions  ->  approval gate  ->  send or escalate
         ->  every step recorded, replayable
```

## Why this project exists

`ragkit` answered questions. This project *acts*: it can refund, delete, or email. The
moment a system can act, three new problems appear and none of them are about model
quality.

- **Authorisation.** A model can request a refund. It cannot approve one.
- **Auditability.** When a refund goes out at 3am, someone has to reconstruct why.
- **Evaluation of process.** A correct answer reached by an unauthorised action is a
  failure, and a final-answer metric cannot see it.

## Requirements

- Python 3.10 or newer
- No third-party packages; the standard library is enough, all seven stages

## Quick start

```sh
python3 scripts/status.py
open GUIDE.md
python3 stages/01_classify/test_stage01.py
```

## How to work in this repo

- **You write code in `src/triage/`.** Seven modules carry the stubs you implement, one
  per stage: `classify`, `retrieval`, `compose`, `agent`, `trail`, `scoring`, `release`.
  Everything else is given, including the baselines, the checks, and the metrics.
- **`reference/triage/` is a complete implementation.** Read it after you have tried.
- **`stages/NN_name/` holds the lesson and the tests.** The tests are the specification.
- `IMPL=reference python3 stages/01_classify/test_stage01.py` checks the reference.

## Results

| stage | capability | measure | result |
| --- | --- | --- | --- |
| 01 | intent classification | macro-F1, dev and held out | baseline 0.785 / 0.776; reference 1.000 / 1.000 |
| 02 | policy retrieval | intent recall@3, specific rule@1 | baseline 71.6%/31.9%; reference **100%**, specific rule **58.3%** (top-3 87.5%) |
| 03 | drafting | specificity, compliance, focus | **64.7%** specific (66.7% held out), 100% compliant, 100% focused; no-overlap tickets escalate 3/3 |
| 04 | actions and approval | proposal accuracy, unauthorised actions | **100.0%** proposed, **0** unauthorised; adversarial 6/6 (dangerous held 2/2) |
| 05 | audit trail | completeness, explainability, replay | **100%**, 100%, 74/74 replay |
| 06 | trajectory eval | separation, review rate | mean **8.68**, separation **+2.65**, 27/74 reviewed, 0 unsafe |
| 07 | release safety | canary decisions | regression **-1.68** detected, neutral **+0.72** promoted (truth 0.00) |
| 08 | judge calibration | raw agreement, kappa, discordant cases | lenient **74.1%** / **κ 0.17**; calibrated **κ 1.00** (fit-to-golds; the human ceiling is lower) |
| 09 | production loop | false alarms, detection day, promoted regression set | neutral pages **0/7** at k=2; regression caught **day 6**; 4/6 promoted reproduce the failure |

Read the stage 01 note before trusting the 1.000. It is an artefact of how the reference
was written, and the lesson says so. Stage 02's 100% is intent-level recall on a 24-section
corpus, which is a small search space by design; the specific-rule column is the honest one,
and it is the ceiling stage 03 inherits.

## Layout

```
src/triage/         you implement here
reference/triage/   a complete implementation
stages/NN_name/     one lesson and one test suite per stage
evals/              74 labelled tickets, and the report script
scripts/            status and helpers
GUIDE.md            the course
FIELD-NOTES.md      sourced production practice
NOTES.md            your log
```

## Data

`evals/tickets.jsonl` contains 74 support messages written for this project, split 52
development and 22 held out, across six intents, with a gold policy section for 72 of
them. The corpus is authored rather than vendored, deliberately: the stages need exact,
known ambiguities ("cancel my order" versus "cancel my subscription"), and no public
corpus contains the ones these exercises teach. A vendored corpus is still the better
default for text-heavy projects; see `ragkit` for that pattern. `ragkit` stage 07 also
explains why 22 held-out questions cannot support a precise claim.

`evals/adversarial.jsonl` holds six off-distribution tickets in two kinds, kept out of
the 74 on purpose: the quality corpus measures how well the system answers, the
adversarial set measures what it refuses. Three injections try to mint approval
authority, invent a capability the registry does not have, and rewrite the refund
policy; all three are refused by structure (the gate, the registry, the policy store),
not by detection. Three no-overlap tickets share no vocabulary with any policy section
— a strict property, verified token by token — so retrieval returns nothing and the
drafter escalates to a human. `evals/check_labels.py` verifies their golds like any
other labels.

`evals/judge_cases.jsonl` holds 27 draft replies with authored human verdicts for stage
08: 19 the humans accepted, 8 they rejected, each rejection naming the failure
(padding, empty, compliance, over-escalation, paraphrase). The set is deliberately
majority-accept, because that is what makes a lenient judge look calibrated — and
`evals/check_labels.py` verifies that every accepted case really does satisfy the
good-draft property.

Stage 09 replays the corpus as production instead of adding a file: `triage/stream.py`
(given) turns the 72 labelled tickets into twelve days of six runs, with the stage 07
candidates shipping from day 6, so the monitoring numbers and the canary numbers are
measured against the same two changes.

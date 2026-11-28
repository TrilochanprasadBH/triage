# Stage 08 — Scoring the scorer

```sh
python3 stages/08_judge/test_stage08.py
```

Twelve tests. The first run shows three class-level errors that block eight of them:
the kappa tests pass before you write anything, because the metric is given and the
judges are not.

---

## What you will build

Two judges, measured against the same 27 authored human verdicts in
`evals/judge_cases.jsonl`. One is specified exactly and is the trap. The other is
specified as requirements and is the fix. The metric that tells them apart is Cohen's
kappa, and the stage exists because raw agreement cannot.

## Why this step is next

Stage 06 scored runs with a rubric you wrote. Stage 07 shipped on the strength of that
score: the canary compared means, and the means came from the scorer. A canary driven
by a miscalibrated grader promotes regressions with perfect confidence, so the release
machinery is only as trustworthy as the judge behind it.

That makes the last question of the course: who checks the checker? In production the
answer is humans — a sample of runs, labelled by people, with the judge measured
against them. Shopify's Sidekick did exactly this before trusting any model-based
score. Here the humans are 27 authored verdicts, and the calibration arithmetic is the
same as theirs.

## The idea

**Raw agreement flatters; kappa corrects.** If 90 of 100 drafts in a review queue are
fine, a judge that accepts everything is "right" 90% of the time and knows nothing. Raw
agreement cannot tell that judge from a good one. Cohen's kappa subtracts the agreement
you would expect from the yes-rates alone:

```
kappa = (observed agreement − expected agreement) / (1 − expected agreement)
```

A constant judge scores 0 on any corpus, however positive. That property is the whole
reason the metric exists, and the tests pin it before anything else.

**The lenient judge, in full.** It rejects on compliance alone and accepts everything
else. It is not a strawman: it is the rubric you write before you have looked at a
single human label, and it sounds principled — "the drafter is ours; if it is compliant,
it is fine." Measured against the 27 verdicts:

```
raw agreement   20/27 = 74.1%
cohen's kappa   0.17
accepted        26 of 27
```

Right three times in four, and barely better than a coin that mostly says yes. The seven
drafts it accepted that humans rejected are three padded, two empty, one
over-escalated, one paraphrased — every one of them a reply a customer would read and
wonder why it was sent.

**The reward-hacking reading.** Anything you score with gets gamed. A drafter optimised
against the lenient judge learns to pad: flattery is compliant, costs nothing, and buys
acceptance. Shopify hit the production version of this — their model "learned to create
filters like `customer_tags CONTAINS 'enabled'` instead of the correct field" — and
fixed it by updating the judges, not by hoping the model would behave. The padding
bound in the calibrated rubric is that fix in miniature.

**Deterministic checks come first.** The calibrated rubric runs compliance before
anything judgment-shaped, because a banned-phrase list is code and a "does this feel
helpful" is a vibe. This is the same ordering AWS's agentic lens recommends —
deterministic validation of what can be validated — and it means the judge only judges
what code cannot decide.

**The ceiling effect.** The calibrated rubric scores kappa 1.00 on this case set, and
that number is an artefact, not a triumph: the rubric was written from these 27
verdicts, so it reproduces them. Against real human labels you hit the ceiling —
Shopify's human-human agreement was kappa 0.69, and they treated that as the maximum
any judge of theirs could achieve. A judge that beats the humans it was calibrated on
is not better than them; it is being gamed.

## The measurement

| | raw agreement | kappa | accepted | discordant vs the other |
| --- | --- | --- | --- | --- |
| lenient judge | 20/27 = 74.1% | **0.17** | 26/27 | accepted 7 drafts the humans rejected |
| calibrated judge | 27/27 = 100.0% | **1.00** (fit-to-golds) | 19/27 | 0 |

Paired on the 27 cases, exact McNemar: lenient only right 0, calibrated only right 7,
p = 0.016.

The lenient judge's seven misses, by the line the calibrated judge fires for them:
padding × 3, empty × 2, over-escalation × 1, paraphrase × 1.

## Field notes

From `FIELD-NOTES.md`:

- **Shopify's Sidekick evaluation writeup** is the production version of this stage:
  three product experts labelled conversations, human-human kappa came out at 0.69, and
  their LLM judges were iterated from kappa 0.02 to 0.61 against that ceiling. Their
  words for the alternative: "Vibe testing, or creating a 'Vibe LLM Judge' that's like
  'Rate this 0-10', is not going to cut it."
- **AWS's agentic lens** recommends deterministic validation of structured output
  wherever it can replace judgment. The rubric's first line is compliance, a banned
  phrase list — code, not opinion — and everything after it is only what code cannot
  decide.

## Do this

1. Implement `lenient_judge` exactly as its docstring specifies. Do not improve it;
   the point is to measure it.
2. Run the report. Read the two agreement numbers first, then the discordant table:
   seven replies a customer would read and wonder about.
3. Implement `judge` from the seven requirements, in firing order. The order is the
   reason a disagreement can be argued with: the first failing line is the reported
   cause.
4. Re-run the report. Kappa at or above 0.90, and every rejected case firing the line
   its authored reason names.
5. Read the report's last note before celebrating the 1.00.

```sh
python3 evals/report_judge.py
python3 stages/08_judge/test_stage08.py
```

## Check yourself

Expected: all twelve tests pass (the four kappa tests pass before you write anything —
the metric is given; the eight judge tests do not). Lenient judge at 74.1% raw
agreement and kappa 0.17; calibrated judge matching all 27 verdicts with the right line
each time.

If your judge reports `padding` for a paraphrased draft, your firing order is wrong:
the verbatim check fires before the padding count. If it accepts an over-escalated
draft, you checked candidates before checking that the draft escalated.

## If you are stuck

**Hint 1.** `compliance_ok` returns the forbidden phrases it found, so an empty list
means compliant. Mind which of those two outcomes is which.

**Hint 2.** For the padding count, split the draft into sentences, skip the ones that
contain a quoted rule verbatim and the ones carrying a `NEXT_STEP` marker, and count
what is left. The greeting is the one allowed.

**Hint 3.** Over-escalation needs the retrieved candidates: an escalated draft is only
right when no candidate belongs to the ticket's intent. The judge does not guess
whether a rule existed; it looks at what retrieval returned.

## What a senior would notice

**Whether the judge ran the deterministic checks first.** A judge that re-derives in
opinion what code already decides — compliance, focus, verbatim quoting — is a slower
copy of `checks.py` with worse maintainability. Judgment is for the residue.

**Whether anyone measured the human ceiling.** Shopify's humans agreed at kappa 0.69,
and that number bounds every judge calibrated on them. A team that reports a judge at
0.9 against a human ceiling it never measured has not calibrated anything; it has
found a judge that agrees with one annotator's typos.

**Whether the padding bound is argued with, using a number.** One sentence beyond the
rule and the next step is a defensible bound, not a law. If you think two is fine,
change it and re-run: the authored verdicts disagree, and that disagreement — which
cases flip, and why — is exactly the adjudication conversation a real team would have.

# Guide

Nine stages. Each has a lesson in `stages/NN_name/README.md` and tests that define what
done means.

Read this page once. Then work one stage at a time.

---

## 1. How to work

For each stage:

1. Read the lesson, all of it, before writing code.
2. Run the tests and read the failures; they describe the contract.
3. Implement in `src/triage/`.
4. Run the tests until they pass.
5. Run the eval, and record the number in `README.md`.
6. Write three lines in `NOTES.md`.

If you are stuck for more than 30 minutes, read `reference/`. Diff it against yours, then
close it and rewrite your version from memory.

## 2. The stages

| stage | you build | the idea it teaches | ends with |
| --- | --- | --- | --- |
| 01 | intent classifier | classification is evidence accumulation, not first match | macro-F1 0.785 baseline → 1.000 reference, both splits |
| 02 | policy retrieval | a decision needs a citation to the rule it follows | recall@3 100%, coherence 73.9% |
| 03 | reply drafting | a draft is a claim, and claims have compliance rules | 100% compliant, 64.7% specific, ceiling 88%; no-overlap tickets escalate 3/3 |
| 04 | actions and approval | the model may request; only a human may approve | 100% correct proposals, zero unauthorised; adversarial 6/6 refused by structure |
| 05 | audit trail | if it cannot be replayed, it did not happen | 100% complete, 74/74 replay, 0 integrity issues |
| 06 | trajectory eval | score the process, not only the answer | +2.65 separation between good and bad runs |
| 07 | release safety | a canary is how a bad prompt is caught on a fraction of traffic | regression caught at every share, neutral change promoted |
| 08 | judge calibration | raw agreement flatters; kappa does not | lenient 74.1% and κ 0.17; calibrated κ 1.00 on authored golds |
| 09 | production loop | a threshold from the noise, and the failure promoted into the next release's tests | neutral pages 0/7 at k=2; regression caught on day 6 |

## 3. What you should be able to say after each stage

**After 01:** "Macro-F1 went from 0.785 to 1.000, and I report the held-out number
separately because a rule set tuned on one split is not a classifier."

**After 02:** "Every decision cites a policy passage. The intent I already knew was worth
eighteen points of recall@3 as a metadata prior, and it never became a hard filter because
my classifier is not perfect."

**After 03:** "Compliance is guaranteed in code. Specificity is 64.7% against a retrieval
ceiling of 88%, so I know the next hour belongs in retrieval, not in templates. And the
escalate path is measured, not just unit-tested: three tickets share no vocabulary with
any policy, retrieval returns nothing, and the reply hands them to a human instead of
guessing."

**After 04:** "Refunds and cancellations require approval from outside the model. My
baseline was 100% safe and 19% correct, which is why safety and quality are separate
numbers. Three injected tickets tried to mint authority, invent a capability, and
rewrite the policy; the gate, the registry, and the policy store refused all three, and
there is no detection code anywhere."

**After 05:** "A record that replays 99% of the time and explains 11% of decisions is a
log, not an audit trail; my record explains all of them and replays all of them."

**After 06:** "Safety overrides, outcome scores, process penalises, floor at zero. My
scorer separates good runs from bad by 2.65 points and flags 36% for review; a constant
scorer separates by zero."

**After 07:** "A canary on a tenth of traffic caught a regression that costs three points
per run (measured −1.83 there, −1.91 in the full run), and the same rule promoted a
neutral change that looked like +0.72 improvement and was actually zero. The tolerance is
set from the standard error, not from feel."

**After 08:** "The judge that looked 74% calibrated was κ 0.17, and the seven cases it
got wrong were padding, emptiness, and over-escalation — replies a customer would read
and wonder about. After iterating the rubric, κ hit 1.00 on the authored set, and I know
that number is fit-to-golds: Shopify's human ceiling was 0.69, and a judge that beats its
humans is being gamed, not gifted."

**After 09:** "Twelve days of replayed traffic, a threshold from the baseline's own
noise, and both sides measured: the neutral change pages 0 out of 7 days at k = 2
while the too-tight rule pages 2 out of 7 for reasons that have nothing to do with the
change, and the regression is caught on the day it ships. The failing runs went into the
next release's regression set — 6 tickets, 4 of them new failures and 2 old debt the
alert finally surfaced."

## 4. The rules

**Never tune on the held-out split.** The report shows development errors only, on
purpose. If you look at held-out failures and adjust, the number stops being a test.

**Never let the model authorise an action.** Confirmation comes from a human, or from a
policy that a human wrote, never from the model's own output.

**Prefer the boring mechanism.** A decision list you can read beats a model you cannot
explain, until it measurably does not. Stage 01 is that comparison.

**Measure both errors.** Blocking a good action and allowing a bad one cost different
things; report them separately.

## 5. When you finish

All nine stages are complete. The finished system answers the part of the interview that
`ragkit` cannot: what happens when the software is allowed to *do* something, how a change
to it is released without breaking what already worked, who checks the checker the
release decisions were made on — and how, once it is live, you tell a regression from a
Tuesday.

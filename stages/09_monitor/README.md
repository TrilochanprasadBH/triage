# Stage 09 — The production loop

```sh
python3 stages/09_monitor/test_stage09.py
```

Thirteen tests. The first run shows ten errors: the three monitor functions are stubs,
and the stream tests cannot build a stream until the earlier stages exist.

---

## What you will build

Three small functions — a baseline, a threshold rule, a promotion filter — and the
measurement that makes each of them argue with a real failure mode: a change that
should pass, a change that should page, and the loop that turns a confirmed failure into
a regression case.

## Why this step is next

Stage 07 decided a release before any traffic saw it, on a canary of a fraction of the
corpus. Stage 08 checked the judge those decisions were scored with. Neither answers
the question that arrives a week later: the change passed, it shipped to everyone, and
now the daily numbers move — is that the change, or is that Tuesday?

Anthropic's eval guide describes teams without an answer to that question precisely:
stuck in "reactive loops—catching issues only in production, where fixing one failure
creates others", unable to "distinguish real regressions from noise". This stage is the
distinction, as arithmetic.

## The idea

**The number to watch is a daily mean, and the threshold comes from its noise.** The
stream replays the 72 labelled tickets as twelve days of six runs, scored by the stage
06 rubric. The first five days run the production drafter and form the baseline window:
mean 8.83, sd 0.73. The alert threshold is `mean − k·sd` — the same derivation stage 07
used for its tolerance, running online: a day pages only when it falls further below the
baseline than the baseline itself wanders.

**`k` is the trade-off, and both sides are measurable.** At `k = 2.0` the neutral
candidate (`reword`, whose true delta stage 07 measured at 0.00) pages nobody, and the
regression (`no_rule`, true delta −1.91) is caught on day 6 — the day it shipped. At
`k = 0.5` the neutral candidate pages twice, on days 10 and 11, four days after it
shipped and for reasons that have nothing to do with it. That last detail is the whole
argument against tight thresholds: a false page is not just noise, it is a page that
does not even point at a change, and an on-call that gets pages like that stops reading
them. Stage 07 made this point about rollback rules; online it compounds.

**Monitoring is reactive, and that is its honest limit.** The catch on day 6 means six
runs met the regression before the number moved. Anthropic's layer table says it
plainly: production monitoring is "reactive; problems reach users before you know about
them" and "lacks ground truth for grading". The canary in stage 07 is the layer that
catches it earlier; monitoring is the layer that catches what the canary missed. The
Swiss cheese framing is the point of having both.

**The loop has to close, or the monitoring is decoration.** An alert says *that* quality
moved. The run reasons say *what* moved. The promoted set — the tickets from the first
alerted day whose runs failed the citation component — is what the next release gets
tested against. Braintrust's pipeline makes the same move: "confirmed production
failures are promoted into the evaluation dataset as regression cases".

**The promotion surfaces old debt too, and the honest report says so.** Of the six
tickets promoted from day 6, four reproduce the failure (each drops three points under
the shipped version) and two were already failing citation under production. The alert
did not create those two; it surfaced them. Crediting every promotion to the release
would be the same inflation this course has refused everywhere else.

## The measurement

Twelve days, baseline = days 1–5 (mean 8.83, sd 0.73), candidate live from day 6:

| stream | k = 2.0 | k = 0.5 |
| --- | --- | --- |
| reword, truth 0.00 | **0/7** days page | 2/7 days page, first on day 10 |
| no_rule, truth −1.91 | **7/7** days page, first on day 6 | 7/7 days page, first on day 6 |

The regression's daily means sit at 7.0 and below from the ship day onward; the
threshold at k = 2 is 7.38. The neutral stream's lowest post-ship day is 7.5 — inside
the noise, which is exactly what the threshold is for.

Feedback loop on the first alerted day: 6 tickets promoted, 4/6 reproduce the failure
under the shipped version, 2 were pre-existing citation failures under production.

## Field notes

From `FIELD-NOTES.md`:

- **Anthropic's eval guide** gives the layer its honest limits — reactive, noisy,
  without ground truth — and the frame for stacking it: "no single evaluation layer
  catches every issue. With multiple methods combined, failures that slip through one
  layer are caught by another."
- **Braintrust's prompt CI/CD pipeline** is the loop this stage closes: rollback
  triggers set before rollout, staged exposure, and confirmed production failures
  promoted into the evaluation dataset as regression cases. Stage 07 built the decision
  core of that pipeline; this stage builds the feedback tail.

## Do this

1. Read `src/triage/monitor.py` and the three contracts.
2. Implement `baseline`: two-pass arithmetic, sample standard deviation.
3. Implement `detect`: one comparison against a threshold derived from the noise.
4. Implement `promote`: a filter over run reasons.
5. Run the report twice — once as written, once asking what `k = 0.5` would have done
   to the neutral change.

```sh
python3 evals/report_monitor.py
python3 stages/09_monitor/test_stage09.py
```

## Check yourself

Expected: all thirteen tests pass. Neutral stream silent at k = 2 with the too-tight
rule measured at 2/7 pages; regression caught on its first day; the promoted set
reproducing the failure or already failing under production, with both counts reported.

If the neutral stream pages at k = 2, your threshold is tighter than the noise. If the
regression is not caught on day 6, check the direction of the comparison and remember
the window starts after the baseline.

## If you are stuck

**Hint 1.** `baseline` is mean and sample sd: divide the squared deviations by n − 1. A
window of one day has no spread, and the contract says what to return for zero days.

**Hint 2.** `detect` returns indices into the window it is given, not day numbers. The
report converts them; the tests do not.

**Hint 3.** `promote` looks for `"citation"` among a run's `reasons`. The reasons are
named components that failed, stage 06's contract, so no score inspection is needed.

## What a senior would notice

**Whether the threshold is derived or felt.** The number to ask about is not k but
where k came from: it multiplies the baseline's own spread, so the alert rule changes
when the traffic changes. A threshold that survives a traffic change without anyone
re-deriving it is a constant wearing a formula's clothes.

**Whether anyone owns the page.** Stage 07 asked who works the `needs_approval` queue;
the same question returns here. Detection day 6 with a promoted set nobody acts on is a
dashboard, and the regression stays live. The loop's last step has an owner and a
deadline, or it is theatre.

**Whether the window is big enough to trust.** Five days give a rough sd from five
points; production uses weeks. The lesson's numbers are stable because the stream is
deterministic, and the honest note says so: defend the rule, not this particular draw.
A team that reports a threshold from five days of data without saying so has calibrated
an alarm, not a monitor.

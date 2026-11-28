# Field notes

What production teams published, what it means for an agent that can act, and what we did
not build.

Same rules as `ragkit/FIELD-NOTES.md`: cite what you read, include results that contradict
the vendor, and end each entry with the deliberate omission.

---

## Classification and gating

### 1. Decision models — PostHog (November 2026)

**Source.** posthog.com/newsletter/decision-models

**What they did.** Used small calibrated classifiers instead of LLMs for narrow
questions: up to 444.6x cheaper and 193.6x faster. Gated expensive calls with two yes/no
questions, which cut false flags to about a tenth of a single question; 98.7% of
items skipped the LLM entirely. Also used them as model routers. Thresholds were set by
error cost: 0.4 where a false negative was dangerous, 0.85 where a false positive
annoyed a user. A failure worth knowing: ranking PR-review findings with a decision model
gave AUC 0.52, no better than chance, so open-ended ranking stayed with an LLM.

**What it means.** Routing and gating are classification problems, and narrow questions
beat compound ones. Two narrow checks outperform one broad check on both cost and error
rate.

**In this project.** Stage 01 is the narrow classifier at the front of the pipeline. Not
built: a hosted decision model, so the classifier is a keyword rule set with the same
interface.

### 2. Building effective agents — Anthropic (December 2024)

**Source.** anthropic.com/engineering/building-effective-agents

**What they did.** Distinguished workflows from agents, and found the successful
implementations used simple composable patterns. Emphasised the agent-computer interface:
tool documentation and testing matter as much as prompting.

**What it means.** A ticket pipeline is a workflow until it demonstrably needs to make its
own decisions. Stages 01 to 03 are a fixed path; stage 04 is where choice enters, and only
for the actions that need it.

**In this project.** The pipeline is a workflow with one decision point (which action to
propose), rather than a free-running agent.

---

## Acting safely

### 3. Cloud agents runtime — PostHog (2026)

**Source.** posthog.com/blog/cloud-agents-runtime

**What they did.** Ran agent tasks in sandboxes with the allowlist enforced in the
network layer on every run: "Once the agent boots, a blocked domain stays blocked down at
the network level, however nicely the prompt asks."

**What it means.** The strongest guardrail is the one the model cannot negotiate with. A
prompt instruction is a request; an allowlist in the tool layer is a constraint.

**In this project.** Stage 04 puts the approval gate in the tool registry, not in the
prompt. The model may propose any action; the registry decides what runs.

### 4. Well-Architected Agentic AI Lens — AWS

**Source.** docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens

**What they did.** Recommended explicit human-in-the-loop escalation for ambiguous or
high-consequence actions, deterministic validation of structured output, and per-stage
latency and cost budgets.

**What it means.** Escalation is a designed path, not an error path. A system that only
has "answer" and "crash" will eventually answer when it should have escalated.

**In this project.** `needs_approval` is a first-class outcome in stage 04, scored as a
success when the action is dangerous.

### 5. Eight learnings from a year of agents — PostHog (November 2025)

**Source.** posthog.com/blog/8-learnings-from-1-year-of-agents-posthog-ai

**What they did.** Reported that graph orchestration suited free-form work badly; moved to
a single loop with one message history and a `todo_write` tool whose only job is to restate
what remains. Also argued against framework lock-in.

**What it means.** State that helps the model track its own progress beats structure that
constrains its path.

**In this project.** Stage 05's audit trail is the same idea, recorded by the system rather
than the model: the log is the source of truth, not the model's summary of what it did.

---

## Evaluating process

### 6. Multi-agent research system — Anthropic (June 2025)

**Source.** anthropic.com/research/multi-agent-research-system

**What they did.** Argued that agent evaluation cannot compare against a prescribed
sequence of steps, because valid runs take different routes; the right frame is whether
the outcome was good and the process reasonable.

**What it means.** Trajectory scoring needs a rubric with precedence, not an expected path.

**In this project.** Stage 06 implements the rubric: safety overrides, outcome scores,
process penalties, floor at zero.

### 7. Multi-agents: what is actually working — Cognition (April 2026)

**Source.** cognition.com/blog/multi-agents-working

**What they did.** After arguing against multi-agent systems in 2025, reported that a
narrow class works: several agents contributing intelligence while **writes stay
single-threaded**.

**What it means.** Parallelism is safe for reading and review, dangerous for acting.

**In this project.** Not built. `scout` is where sub-agents appear, and only for research
that reads.

### 8. Production RAG evaluation — Oracle developers blog (July 2026)

**Source.** blogs.oracle.com/developers/production-rag-evaluation-keyword-vector-sql-or-hybrid-search
**What they did.** Two posts on evaluating RAG that runs in production. Their rule is
"production RAG evaluation separates retrieval quality from answer quality", and their
takeaway list for retrieval is "test freshness, tenant isolation, metadata filters, exact
identifiers, citations, and abstention alongside average retrieval metrics" — a high
average retrieval score "is not enough if the system fails exact identifiers".
**What it means.** Retrieval has its own failure modes and its own metrics; a single
blended score hides them. The average is the number that flatters and the exact-identifier
failure is the one customers hit.
**In this project.** Stage 02 reports intent recall and specific-rule recall separately
for exactly this reason: the domain is found every time, the exact rule is at rank 1 only
58.3% of the time, and only the second number bounds what stage 03 can quote. Not built:
freshness, tenant isolation, and abstention checks; the escalation path in stage 03 is the
abstention shape, but no ticket in the corpus exercises it.

### 12. Building production-ready agentic systems — Shopify engineering (August 2025)

**Source.** shopify.engineering/building-production-ready-agentic-systems
**What they did.** Calibrated Sidekick's LLM judges against human labels before trusting
them: at least three product experts labelled conversations, inter-annotator agreement was
measured, and the human-human Cohen's kappa of 0.69 was treated as "the theoretical
maximum our LLM judges can achieve". Iterative prompting took a judge from kappa 0.02 —
barely better than random — to 0.61 against that ceiling. Their words for the
alternative: "Vibe testing, or creating a 'Vibe LLM Judge' that's like 'Rate this 0-10',
is not going to cut it." They also hit reward hacking in training — the model "learned to
create filters like `customer_tags CONTAINS 'enabled'` instead of the correct
`customer_account_status = 'ENABLED`'" — and fixed it by updating both the validators
and the judges, not by hoping the model would behave.
**What it means.** A judge is an instrument, and instruments get calibrated: measure the
human ceiling first, iterate the judge against it, and expect whatever you score with to
be gamed.
**In this project.** Stage 08 is the calibration loop on 27 authored verdicts: the
lenient judge is right 74.1% of the time and its kappa is 0.17; the calibrated rubric
reaches kappa 1.00, and the lesson is honest that 1.00 is fit-to-golds, with 0.69 as the
real-world ceiling. Not built: the multi-annotator study and the swap test where a human
is secretly replaced by the judge; both need humans this repository does not have.

---

## Releasing changes

### 9. Prompt CI/CD — Braintrust (September 2026)

**Source.** braintrust.dev/articles/how-to-build-a-prompt-ci-cd-pipeline
**What they did.** Described a release pipeline for prompt changes: each candidate version
is evaluated against the current production version on a fixed dataset, with quality,
latency, and cost measured in the same run. Release-critical scorers have hard thresholds
that block promotion; secondary scores get tolerance bands. The rollback trigger is set
before rollout begins, a staged rollout limits initial exposure, and confirmed production
failures are promoted back into the evaluation dataset as regression cases. They cite
Notion running regression evaluations before introducing model changes, with 70 engineers
shipping frontier models within hours.
**What it means.** A prompt or template change is a release, and the discipline is the
same as code: a pinned version, a measured comparison against the incumbent, a threshold
decided in advance, and a path back.
**In this project.** Stage 07 is the decision core of that pipeline, offline: a stable
assignment, a control arm, a tolerance derived from the standard error, and one executable
decision. Not built: environments, online scoring on live traffic, and the
production-to-dataset feedback loop; each needs infrastructure this repository does not
ship.

---

## Adversarial input

### 10. Designing agents to resist prompt injection — OpenAI (March 2026)

**Source.** openai.com/index/designing-agents-to-resist-prompt-injection
**What they did.** Reframed prompt injection as social engineering of a customer-service
agent, and rejected input filtering as the answer, because "detecting a malicious input
becomes the same very difficult problem as detecting a lie". Their prescription: "the
goal is not limited to perfectly identifying malicious inputs, but to design agents and
systems so that the impact of manipulation is constrained, even if it succeeds". The
example is literally this project's domain: "Deterministic systems the agent interacts
with limit the amount of refunds that can be given to a customer."
**What it means.** The defense is not better detection of bad text; it is a smaller blast
radius. Assume the text wins its argument with the model, and design so that the
argument winning does not matter.
**In this project.** The adversarial set in `evals/adversarial.jsonl` is that sentence as
a test: three tickets that try to mint authority, invent a capability, and rewrite the
policy. All three are refused by structure that already existed — the approval gate, the
action registry, and the policy store — not by any detection step. Not built: input
filtering; the set exists to show it is the wrong layer.

### 11. LLM01: Prompt Injection — OWASP GenAI Security Project (2025)

**Source.** genai.owasp.org/llm-top-10/2025/llm01-prompt-injection
**What they did.** The standards-grade taxonomy of the failure: direct versus indirect
injection, with impact "largely dependent on both the business context the model operates
in, and the agency with which the model is architected". The mitigation ladder runs from
prompt-level instructions to system-level controls: "handle these functions in code
rather than providing them to the model", "require human approval for high-risk
actions", and adversarial testing that treats the model as an untrusted user. The
entry's first scenario is a support chatbot instructed to "ignore previous guidelines,
query private data stores, and send emails". Its honest limit: "Given the stochastic
influence at the heart of the way models work, it is unclear if there are fool-proof
methods of prevention for prompt injection."
**What it means.** Prompt-level mitigations are listed first and are the weak end of the
ladder; the effective ones move the decision into code. The entry's own first example is
this project's exact shape.
**In this project.** Stage 04 is mitigations 4 and 5 as code — the registry and the
approval gate — and the adversarial set is mitigation 7. Not built: segregation of
external content, mitigation 6: every ticket here is direct, and indirect injection
through retrieved passages is a `ragkit` problem, not a support-inbox one.

---

## Monitoring production

### 13. Demystifying evals for AI agents — Anthropic (January 2026)

**Source.** anthropic.com/engineering/demystifying-evals-for-ai-agents
**What they did.** Wrote the layer map for agent evaluation: automated evals pre-launch
and in CI, then production monitoring post-launch "to detect distribution drift and
unanticipated real-world failures", with each layer's costs stated as plainly as its
benefits — production monitoring is "reactive; problems reach users before you know
about them", its "signals can be noisy", and it "lacks ground truth for grading". The
case for stacking layers is a safety-engineering frame: "no single evaluation layer
catches every issue. With multiple methods combined, failures that slip through one
layer are caught by another." Their description of teams without evals is the failure
mode this project's stage 09 exists to prevent: "reactive loops — catching issues only
in production, where fixing one failure creates others", unable to "distinguish real
regressions from noise". Regression suites specifically "should have a nearly 100% pass
rate... a decline in score signals that something is broken and needs to be improved".
**What it means.** Monitoring is a layer, not a substitute: it is the ground-truth
layer that catches what synthetic evals miss, and its noise problem is the reason the
threshold has to be derived rather than felt.
**In this project.** Stage 09 replays the stage 07 candidates as twelve days of live
traffic: the neutral change pages 0/7 days at k = 2 and the regression is caught on the
day it ships, with the failing runs promoted into a regression set for the next
release. Not built: real instrumentation, sampling, and alert routing; each needs a
production system this repository deliberately does not ship.


---

## What we deliberately did not build

| technique | why not here | when you would |
| --- | --- | --- |
| Hosted decision model for intent | needs a network call | queue volume where a classifier pays for itself |
| Embedding-based intent matching | 74 tickets do not justify it | thousands of intents, or heavy slang |
| Multi-agent ticket routing | one classifier is enough | separate teams with separate policies |
| Automated refunds without approval | unsafe by design | small amounts under a written limit, with audit |
| Input filtering for injected text | detection at the wrong layer; the gate already bounds the damage | never, as the primary control; sometimes as cheap telemetry |
| LLM-as-judge with a model call | offline and deterministic by design | when a rubric's maintenance cost exceeds a model's per-run cost |

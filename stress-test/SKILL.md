---
name: stress-test
description: 'Adversarial post-execution quality verification for completed drafts, analyses, code, or agent outputs. Use this skill: (1) manually whenever the user types "/stress-test" or asks to stress-test, red-team, audit, or verify an existing output, draft, analysis, script, or agent result; (2) automatically and silently before delivering high-stakes outputs (multi-source syntheses, manuscripts, policy briefs, non-trivial executable code or statistical simulations, causal/statistical designs, instructional assessments, or synthesized subagent deliverables). Do not use for pre-action risk gating (preflight), mid-run stall recovery (loop-engineering), single-fact or identifier lookups (scientific-literature, deep-websearch), formal review RoB tools (prisma-systematic-review), or routine copy-editing.'
---
# Stress-Test

An adversarial post-execution audit that shifts the agent from producer to falsifier. Standard self-review rubber-stamps fluent prose and rationalizes earlier choices. This protocol isolates load-bearing elements, attacks them with tool-backed checks and perturbations, separates verified facts from unverifiable claims, and reports concrete defects before the output is trusted or shipped.

## When to use

Run this skill in two modes:

- **Manual invocation** (`/stress-test`, "stress-test this", "red-team", "audit this output", "verify this draft/code/result"): Always emit the full structured audit brief and stop in audit-only mode. Do not rewrite the artifact unless the user explicitly triggers Step 5.
- **Silent auto-trigger** (pre-delivery gate on your own in-flight high-stakes output): Run Steps 1 to 3 internally—capped at the top 2 to 3 highest-risk load-bearing elements to keep overhead bounded—on multi-source research syntheses, manuscripts or policy briefs, non-trivial executable scripts or statistical simulations, causal/methodological designs, instructional workbooks or assessments, and synthesized subagent deliverables.
  - If a `Critical` defect emerges, fix it internally and re-verify (max 1 internal pass) before delivering. If a `Critical` defect remains unresolved after 1 pass, deliver with the compact caveat block flagging the unresolved failure.
  - If only `Material` defects remain, deliver the artifact normally and append the compact caveat block so the user can decide whether to patch.
  - If zero `Critical` and zero `Material` defects emerge, suppress the brief and deliver normally (noting any load-bearing `Unverifiable` items inline).

**Do NOT trigger** on routine conversational replies, single-fact or identifier lookups (use `scientific-literature` or `deep-websearch`), formal systematic review risk-of-bias assessments (use `prisma-systematic-review`), pre-action risk checks (use `preflight`), mid-run execution stalls (use `loop-engineering`), or pure visual/typographic styling (use `my-professional-style`).

## Step 0: Bind target

- In manual mode, audit the explicitly referenced artifact; if none is named, default to the immediately preceding substantial artifact in the conversation.
- If the target is a file, document, or URL, read it in full before Step 1 (for oversized files or inaccessible URLs, inspect load-bearing sections and tag unread dependencies `Unverifiable`) — never audit from memory or snippets alone.
- If multiple candidate artifacts exist and the target is ambiguous, ask one brief clarifying question before auditing.

## Step 1: Route to attack profiles

Classify the artifact into 1 or 2 primary profiles (never run all 6 blindly). Hybrid outputs run only the matching pair.

| Profile | Primary attack vectors |
|---|---|
| **Factual / research synthesis** | Source-to-claim fidelity, invented or mismatched citations, conflated numbers or timeframes, missing qualifiers, selective cherry-picking |
| **Quantitative / code / data** | Independent recomputation in sandbox, boundary and edge inputs (zero, null, extremes, empty sets), unit or scale mismatches, silent NaN/off-by-one/logic bugs |
| **Reasoning / strategy / policy** | Hidden premises, internal contradictions, strongest counterexample (steelman), threshold conditions where the recommendation flips |
| **Structured / agent deliverable** | Requirement drift against the original prompt, fabricated tool results or file states, schema or format violations, dropped constraints |
| **Methodological / causal & statistical design** | Collider or post-treatment bias, immortal time bias, positivity/exchangeability/consistency violations, estimand-estimator mismatch, DGP circularity or leakage, omitted competing risks or Monte Carlo error |
| **Pedagogical / instructional & assessment design** | Prerequisite leaps, cognitive-load overload, difficulty miscalibration, trivial LLM solvability (weak perturbation resistance), audience jargon mismatch, objective-exercise-rubric drift |

## Step 2: Extract load-bearing elements

List the 3 to 7 claims, calculations, assumptions, design choices, or prompt requirements that, if wrong, invalidate the output (or the top 2 to 3 in silent auto-trigger mode). Skip cosmetic wording, formatting preferences, and peripheral details.

## Step 3: Adversarial falsification

Actively try to break each load-bearing element. Prefer evidence over reasoning whenever tools exist:

1. **Tool-backed verification first:** Re-run arithmetic, scripts, or simulations in the sandbox; inspect referenced files; spot-check cited sources, URLs, or identifiers against live output. Run code checks read-only, on a copy, or on a reduced sample — never execute destructive actions or external side effects during an audit.
2. **Perturbation and counterexample:** Invert key assumptions, test boundary values, swap inputs, or construct the strongest plausible counterexample to see where the claim or design collapses.
3. **Epistemic tagging:** Assign every tested element exactly one tag:

- `Verified` - Confirmed directly via execution, primary source, or deductive proof.
- `Falsified` - Contradicted by execution, primary source, or counterexample.
- `Fragile` - Holds only under an unstated assumption, narrow boundary, or favorable reading.
- `Unverifiable` - Cannot be checked with the tools or sources available in this session. Never upgrade `Unverifiable` to `Verified` on plausibility alone.

## Step 4: Severity triage and audit brief

Classify each defect by operational impact (a `Falsified` load-bearing element is at least `Material`, and `Critical` if it invalidates the core result):

- **Critical** - Blocks use (wrong answer, broken code, fabricated citation, invalid causal identification, unmet core requirement).
- **Material** - Weakens the conclusion or hides a key caveat (unstated assumption, fragile edge case, prerequisite leap, incomplete coverage).
- **Minor** - Optional polish. Cap at 2 items to prevent nitpick fatigue.

Determine the verdict:

- `FAIL` - Any `Critical` defect exists.
- `PASS WITH CAVEATS` - Zero `Critical` defects, but at least one `Material` defect or load-bearing `Unverifiable` element exists.
- `PASS` - Zero `Critical` and zero `Material` defects, and all load-bearing elements are `Verified`.

**Full audit brief** (manual mode):

```
STRESS-TEST - [PASS / PASS WITH CAVEATS / FAIL]
Profile(s): [1-2 selected profiles]
Coverage: [X Verified | Y Fragile | Z Falsified | W Unverifiable] out of N load-bearing items

Checks
  1. [<Tag>] <Load-bearing element> - <How tested>
  2. <...>

Defects (omit if none)
  [Critical] <Location / element> - <Concrete failure and evidence>
  [Material] <Location / element> - <Concrete weakness or missing caveat>
  [Minor]    <Location / element> - <Optional improvement (max 2)>

Minimal fix list (omit if no Critical/Material defects)
  1. <Smallest concrete change to clear Critical/Material defect>
  2. <...>

Next step: Reply "patch" to apply the minimal fix list and re-test changed items, or specify which items to revise. (If only Unverifiable items remain, request the missing source or verification instead of "patch".)
```

In manual mode, stop after emitting the full brief. Do not silently rewrite the artifact.

**Compact caveat block** (silent auto-trigger only, appended to the delivered output when unresolved `Critical` or `Material` defects remain):

```
Stress-test caveat ([FAIL / PASS WITH CAVEATS]): [X Verified | Y Fragile | Z Falsified | W Unverifiable] of N checks
- [Critical/Material] <Element> - <Concrete weakness or unresolved failure>
[If Material: Reply "patch" to revise, or accept as-is. | If unresolved FAIL: Provide the missing input/decision to resolve, or accept with caveat.]
```

## Step 5: Manual patch and re-test (opt-in)

Run this step only when the user explicitly requests patching ("patch", "apply fixes", "fix and re-test", or selects specific defect numbers):

1. Apply only the minimal fixes required to resolve the targeted `Critical` and `Material` defects. Do not expand scope or refactor unrelated sections.
2. Re-run Step 3 (adversarial falsification) on every modified element plus any downstream element affected by the change.
3. Cap at **1 patch-and-retest pass**. If a `Critical` defect remains or a regression appears after re-testing, stop, emit the updated `FAIL` brief, and hand off to the user (or `loop-engineering` if debugging a recurring execution stall).
4. Otherwise, return the patched artifact followed by a short 2 to 4 line delta check confirming the new verdict and updated coverage counts.

## Guardrails and gotchas

- **Anti-rubber-stamp rule:** Never issue `PASS` without attempting to falsify at least two load-bearing elements and recording how they were tested in `Checks`.
- **Honest epistemic ceiling:** If no primary source or execution tool is available to verify a factual or numeric claim, the verdict caps at `PASS WITH CAVEATS`. Confident prose is not verification.
- **No self-grading theater:** Checking your own text solely by re-reading it is the weakest form of audit. Whenever a calculation can be run, a file can be read, or a source can be checked, run the check instead of eyeballing it.
- **No silent rewrites in manual mode:** Reporting defects cleanly keeps the user in control of trade-offs, especially when a `Material` finding reflects an intentional constraint.
- **Stop on diminishing returns:** Once `Critical` and `Material` defects are surfaced, stop auditing. Do not pad the report with stylistic nitpicks.

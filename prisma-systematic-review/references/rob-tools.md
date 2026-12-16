# Risk of Bias & Certainty Appraisal Reference

Apply formal Risk of Bias (RoB) assessment in **systematic reviews** (and optionally scoping reviews when planned). Rapid and narrative reviews use a `High / Medium / Low` confidence column with a one-line rationale instead. **Never exclude included studies on RoB score alone**—use judgements for sensitivity analyses and GRADE certainty ratings.

---

## 1. Tool Selection Matrix

| Study Design | Tool | Core Domains |
|---|---|---|
| Individual RCT | **Cochrane RoB 2** | 1. Randomisation process · 2. Deviations from intended interventions · 3. Missing outcome data · 4. Measurement of outcome · 5. Selection of reported result |
| Cluster RCT | **RoB 2 for Cluster-Randomised Trials** | Same 5 domains + **1b. Timing of identification/recruitment of participants** (allocation concealment after cluster randomisation, baseline cluster imbalance, loss of clusters) |
| Non-randomised interventional | **ROBINS-I** | Confounding · Selection · Classification of interventions · Deviations · Missing data · Measurement · Reporting |
| Observational (cohort / case-control / TND) | **Newcastle-Ottawa Scale (NOS)** (or ROBINS-I) | Selection (up to 4★) · Comparability (up to 2★) · Outcome/Exposure (up to 3★) |
| Diagnostic accuracy (single test) | **QUADAS-2** | **Risk of Bias (4 domains):** Patient Selection · Index Test · Reference Standard · Flow and Timing. **Applicability (3 domains):** Patient Selection · Index Test · Reference Standard |
| Diagnostic accuracy (head-to-head comparison) | **QUADAS-C** | Comparative extensions C1–C4 across the 4 QUADAS-2 domains (paired/randomised allocation, independent blinding, identical reference standard, matched timing/invalids) |
| Qualitative | **CASP Qualitative Checklist** | Aims/methodology · Recruitment · Data collection · Researcher reflexivity · Ethics · Rigour of analysis · Value |

---

## 2. Judgement Rules & Summary Table

- **RoB 2:** `Low risk` (all domains Low), `Some concerns` (>=1 Some concerns, no High), `High risk` (>=1 High, or multiple Some concerns substantially lowering confidence).
- **QUADAS-2:** Rate each domain `Low`, `High`, or `Unclear` for both Risk of Bias and Applicability. Pre-specify domain rules (e.g., incorporation bias or unblinded post-hoc threshold selection → `High`; >10% unexplained invalid/missing exclusions in Flow & Timing → `High`).
- **Presentation:** One row per study (or per index-test comparison), one column per domain, plus an Overall column.

---

## 3. GRADE Certainty of Evidence

Rate certainty **per outcome** (or separately for **sensitivity** and **specificity** in DTA reviews): `High`, `Moderate`, `Low`, `Very Low`.

| Direction | Factors | Notes |
|---|---|---|
| **Downgrade (-1 or -2)** | Risk of bias · Inconsistency · Indirectness · Imprecision · Publication bias | For DTA imprecision, evaluate FP/FN impact per 1,000 tested across realistic pre-test probabilities |
| **Upgrade (+1 or +2)** | Large magnitude of effect · Dose-response gradient · Plausible residual confounding opposing effect | Upgrading applies mainly to observational interventional studies without serious RoB; rarely used in DTA |

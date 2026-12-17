# Risk of Bias & Certainty Appraisal Reference

Apply formal Risk of Bias (RoB) assessment in **systematic reviews** (and optionally scoping reviews when planned). Rapid and narrative reviews use a `High / Medium / Low` confidence column with a one-line rationale instead. **Never exclude included studies on RoB score alone**—use judgements for sensitivity analyses and GRADE certainty ratings.

---

## 1. Tool Selection Matrix

| Study Design | Tool | Core Domains |
|---|---|---|
| Individual RCT | **Cochrane RoB 2** | 1. Randomisation process · 2. Deviations from intended interventions · 3. Missing outcome data · 4. Measurement of outcome · 5. Selection of reported result |
| Cluster RCT | **RoB 2 for Cluster-Randomised Trials** | Same 5 domains + **1b. Timing of identification/recruitment of participants** (allocation concealment after cluster randomisation, baseline cluster imbalance, loss of clusters) |
| Non-randomised interventional | **ROBINS-I** | 1. Confounding · 2. Selection of participants · 3. Classification of interventions · 4. Deviations from intended interventions · 5. Missing data · 6. Measurement of outcomes · 7. Selection of the reported result |
| Observational (cohort / case-control / TND) | **Newcastle-Ottawa Scale (NOS)** or **ROBINS-E** (or ROBINS-I) | Selection (up to 4★) · Comparability/Confounding (up to 2★) · Outcome/Exposure ascertainment (up to 3★) |
| Prevalence / cross-sectional | **JBI Checklist for Prevalence Studies** or **Hoy et al.** | Sampling frame · Recruitment · Sample size · Setting description · Coverage · Valid diagnostic identification · Reliability · Response rate |
| Diagnostic accuracy (single test) | **QUADAS-2** | **Risk of Bias (4 domains):** Patient Selection · Index Test · Reference Standard · Flow and Timing. **Applicability (3 domains):** Patient Selection · Index Test · Reference Standard |
| Diagnostic accuracy (head-to-head comparison) | **QUADAS-C** | Comparative extensions C1–C4 across the 4 QUADAS-2 domains (paired/randomised allocation, independent blinding, identical reference standard, matched timing/invalids) |
| Qualitative | **CASP Qualitative Checklist (10 items)** | 1. Clear aims · 2. Qualitative methodology appropriate · 3. Research design appropriate · 4. Recruitment strategy · 5. Data collection · 6. Researcher-participant relationship (reflexivity) · 7. Ethical issues · 8. Rigorous data analysis · 9. Clear statement of findings · 10. Value of the research |

---

## 2. Judgement Rules & Summary Table

- **RoB 2:** `Low risk` (all domains Low), `Some concerns` (>=1 Some concerns, no High), `High risk` (>=1 High, or multiple Some concerns substantially lowering confidence).
- **ROBINS-I:** Rate each domain and overall risk of bias as `Low`, `Moderate`, `Serious`, `Critical`, or `No information` using the **worst-domain rule** (overall risk is at least as severe as the highest-risk domain).
- **QUADAS-2:** Rate each domain `Low`, `High`, or `Unclear` for both Risk of Bias and Applicability. Pre-specify domain rules (e.g., incorporation bias or unblinded post-hoc threshold selection → `High`; >10% unexplained invalid/missing exclusions in Flow & Timing → `High`).
- **CASP Qualitative:** Answer all 10 items (`Yes` / `Can't tell` / `No`) and assign a qualitative overall judgement (`No or very minor`, `Minor`, `Moderate`, or `Serious methodological limitations`) rather than a numeric `0–10` score.
- **Presentation:** One row per study (or per index-test comparison), one column per domain, plus an Overall column.

---

## 3. GRADE & GRADE-CERQual Certainty of Evidence

### 3A. Quantitative & DTA GRADE
Rate certainty **per outcome** (or separately for **sensitivity** and **specificity** in DTA reviews): `High`, `Moderate`, `Low`, `Very Low`.
- **Starting certainty:** RCTs start at **High**; non-randomised studies assessed with **ROBINS-I** also start at **High** (then downgrade for confounding/selection bias per ROBINS-I); observational cohorts assessed without ROBINS-I (e.g., NOS) start at **Low**.

| Direction | Factors | Notes |
|---|---|---|
| **Downgrade (-1 or -2)** | Risk of bias · Inconsistency · Indirectness · Imprecision · Publication bias | For DTA imprecision, evaluate FP/FN impact per 1,000 tested across realistic pre-test probabilities |
| **Upgrade (+1 or +2)** | Large magnitude of effect · Dose-response gradient · Plausible residual confounding opposing effect | Applies to observational studies starting at Low (without serious RoB); rarely used in DTA or ROBINS-I |

### 3B. Qualitative GRADE-CERQual
Rate confidence in each synthesised qualitative review finding (`High`, `Moderate`, `Low`, `Very Low`) across four components: **Methodological limitations** (from CASP), **Coherence**, **Adequacy of data**, and **Relevance**.

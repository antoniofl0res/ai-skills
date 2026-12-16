# Standardised Data Extraction Schema

Pilot the extraction form on **3 to 5 diverse included studies** before full extraction. Group multiple reports from the same trial or surveillance cohort under a shared `study_cohort_id` so participants are never double-counted in synthesis.

---

## Module 1 — Core Fields (All Review Types)

| Field Name | Description / Allowed Values | Notes |
|---|---|---|
| `report_id` | Unique report identifier (`E01`, `E02`, ...) | One row per extracted report/arm |
| `study_cohort_id` | Shared cohort key (`COHORT-1`, `NCT...`) | Prevents double-counting linked papers |
| `first_author_year` | `Surname Year` | |
| `citation_ids` | PMID, DOI, PMCID, or Preprint ID | Flag `[PREPRINT]` if unpublished |
| `country_setting` | Country, care level, endemicity/income setting | |
| `study_design` | RCT, cluster RCT, cohort, TND, cross-sectional, AEFI surveillance | |
| `population_eligibility` | Age range, sex %, clinical inclusion criteria | |
| `sample_size_total` | Enrolled / randomised / analysed N (and per arm) | Distinguish safety vs PP sets |
| `follow_up_duration` | Follow-up window or observation period | |
| `funding_coi` | Sponsor, funder type (public/industry), author COI | |
| `quality_flag` | `High` / `Medium` / `Low` confidence (rapid/narrative) | Or formal RoB summary (systematic) |
| `quality_rationale` | One-line rationale for quality flag or key limitations | |

---

## Module 2A — Interventional & Comparative Observational Reviews

| Field Name | Description | Notes |
|---|---|---|
| `intervention_details` | Regimen, dose, schedule, route, delivery model | Adapt to policy/behavioural/surgical as needed |
| `comparator_details` | Placebo, active control, standard of care, or background rate | |
| `primary_outcome_def` | Exact endpoint definition and ascertainment window | |
| `primary_effect_measure` | RR, OR, HR, VE %, MD, or SMD + 95% CI + p-value | Record events/N per arm where reported |
| `secondary_outcomes` | Secondary clinical, safety, SAE, or adherence outcomes | |
| `cluster_adjusted` | `Yes` / `No` / `NA` (for cluster RCTs) | Record ICC / design effect if unadjusted |
| `subgroup_findings` | Pre-specified modifiers (age, baseline status, setting) | |

---

## Module 2B — Diagnostic Test Accuracy (DTA) Reviews

| Field Name | Description | Notes |
|---|---|---|
| `index_test_platform` | Exact assay/device name and generation | One row per index test arm if comparative |
| `specimen_processing` | Specimen type, storage (fresh/frozen), processing SOP | |
| `threshold_trace_rule` | Positivity threshold or trace-call rule (`Positive`/`Negative`/`Excluded`) | Critical for QUADAS-2 Domain 2 |
| `reference_standard` | MRS / CRS definition, specimen count, culture/molecular mix | Note if composite incorporates index test |
| `tp`, `fp`, `fn`, `tn` | 2x2 contingency table counts against primary reference | Integer counts (or back-calculated + flagged) |
| `sensitivity_pct` | Point estimate (95% CI) | |
| `specificity_pct` | Point estimate (95% CI) | |
| `invalid_indeterminate` | Count and % of invalid/error/uncollected specimens | Check exclusion from 2x2 denominator |
| `blinding_timing` | Index/reference blinding status; sampling interval; prior tx | Feeds QUADAS-2 Domains 2–4 |

---

## Module 3 — Optional Domain-Specific Extensions (Examples Only)

Add domain-specific columns only when required by the review's PICOS/PIRD:
- **Infectious disease / HIV / TB:** Baseline CD4 count, viral load threshold, prior treatment duration, drug-resistance mutations, baseline serostatus, infecting serotype.
- **Vaccines:** Doses received (1 vs 2+), serotype/strain distribution, Brighton Collaboration AEFI level, observed-to-expected (O/E) ratio.
- **Health systems / Qualitative:** Implementation fidelity, acceptability, cost/feasibility, CASP themes.

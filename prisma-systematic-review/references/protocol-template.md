# Protocol Registration Template (PROSPERO & OSF)

Complete this template **before** running formal database searches in full systematic, diagnostic test accuracy (DTA), or qualitative (QES) reviews (and upload to OSF for scoping reviews). Rapid and narrative reviews skip formal registration and document this omission in Methods.

> **Protocol Purity Rule:** Keep protocol text strictly conventional PRISMA-P / PROSPERO / OSF. List all scientifically indicated databases (e.g., PubMed/MEDLINE, Embase, Scopus, Web of Science, WHO Global Index Medicus / LILACS, SSRN, trial registries) **without** mentioning API constraints, subscription boundaries, or script parsers. Operational execution gaps belong exclusively in the Companion Search Audit.

---

## 1. Question Formulation

### Option A — PICOS (Interventional, Effectiveness, or Observational Reviews)

| Element | Definition |
|---|---|
| **P** — Population | Who is included? Age, sex, condition, setting, geography |
| **I** — Intervention / Exposure | Drug, vaccine, care model, policy, or exposure |
| **C** — Comparator | Standard of care, placebo, unexposed group, or none (single-arm surveillance) |
| **O** — Outcomes | Primary and secondary clinical, epidemiological, or safety outcomes + timepoints |
| **S** — Study design | Eligible designs (RCTs, cluster RCTs, cohort, TND, cross-sectional) + minimum follow-up/sample size |

### Option B — PIRD (Diagnostic Test Accuracy Reviews)

| Element | Definition | PROSPERO Mapping |
|---|---|---|
| **P** — Population | Patients with presumptive target condition, age, setting | Participants / population |
| **I** — Index test(s) | Assay/test evaluated, specimen type, processing method, cut-offs/trace rules | Intervention(s) / exposure(s) |
| **R** — Reference standard | Microbiological, histopathological, or composite reference standard | Comparator(s) / control |
| **D** — Diagnosis / Target condition | Target disease/condition + primary metrics (sensitivity, specificity, 2x2 TP/FP/FN/TN) | Outcomes |
| **S** — Study design | Single-gate cross-sectional/cohort/diagnostic RCTs (exclude two-gate case-control unless sensitivity-only) | Types of study to be included |

### Option C — PCC (Scoping Reviews / PRISMA-ScR)

| Element | Definition | OSF / Protocol Mapping |
|---|---|---|
| **P** — Population | Target group, age, geography, or system actors | Participants / target units |
| **C** — Concept | Core intervention, policy, exposure, or phenomenon mapped | Intervention / concept of interest |
| **C** — Context | Setting (urban/rural, LMIC/HIC, primary care, climate/policy environment) | Setting / scope (no comparator required) |

### Option D — SPIDER / PICo (Qualitative Evidence Synthesis)

| Framework | Elements | PROSPERO Mapping |
|---|---|---|
| **PICo** | **P**opulation · **P**henomenon of **I**nterest · **Co**ntext | Map Comparator (Field 18) to `"None (qualitative evidence synthesis)"` |
| **SPIDER** | **S**ample · **P**henomenon of **I**nterest · **D**esign · **E**valuation (views/experiences/themes) · **R**esearch type (qualitative/mixed) | Map Outcomes (Field 21) to qualitative themes/barriers/facilitators |

---

## 2. Eligibility Criteria & Exclusion Reasons

Present inclusion/exclusion rules as a two-column table (**Include if** / **Exclude if**) and lock hierarchical Stage 2 exclusion reasons before screening. Use **concise plain-English labels** in PRISMA flow diagrams, manuscript tables, and prose—do **not** prepend `Code A:`–`Code I:` prefixes in outputs (keep letter codes strictly for optional internal coding columns in screening spreadsheets):

- **Code A** — Wrong population or setting
- **Code B** — Wrong intervention / exposure / index test or specimen
- **Code C** — Wrong or absent comparator / reference standard *(skip for single-arm, PCC scoping, or comparator-free QES)*
- **Code D** — Insufficient outcome, qualitative construct, or 2x2 data (no extractable endpoint/themes)
- **Code E** — Wrong study design (e.g., secondary review, case report, two-gate case-control; exclude pure simulation models unless coupled health-impact/counterfactual models are eligible primary evidence, and in QES exclude quantitative-only surveys lacking qualitative data)
- **Code F** — Follow-up or sampling timing below minimum threshold *(not applicable to cross-sectional QES/scoping)*
- **Code G** — Full text not available after library/author outreach
- **Code H** — Duplicate or overlapping cohort subsumed by another included report
- **Code I** — Abstract-only / conference proceedings without sufficient methodological detail

---

## 3. NIHR PROSPERO Registration Fields (Copy-Ready)

1. **Review title:** [Topic, population, intervention/index test, comparator/reference standard, study type: a systematic review (and meta-analysis)]
2. **Original language title:** [English or original language]
3. **Anticipated or actual start date:** `YYYY-MM-DD`
4. **Anticipated completion date:** `YYYY-MM-DD`
5. **Stage of review at time of submission:** Review not yet started (or specify piloted preliminary searches only)
6. **Named contact:** [Name, email, institutional affiliation, ORCID]
7. **Organisational affiliation:** [Organisation / unit]
8. **Review team members & roles:** [Reviewer 1, Reviewer 2, Arbiter/Statistician + affiliations]
9. **Funding sources / sponsors:** [Grant/institution or "None"]
10. **Conflicts of interest:** [Declarations or "None declared"]
11. **Collaborators:** [Optional external advisors]
12. **Review question:** [One clear question in PICOS or PIRD terms]
13. **Searches:** [Databases, preprint servers, registers, date floor, language policy ("no language restrictions" preferred), grey literature, citation tracking, re-run rule if >6 months]
14. **URL to search strategy:** [OSF / supplementary URL once uploaded]
15. **Condition or domain being studied:** [Target disease/condition]
16. **Participants / population:** [Inclusion and exclusion rules, disaggregation rule for mixed cohorts]
17. **Intervention(s), exposure(s) / Index test(s):** [Exact definitions, dosing/processing, threshold rules]
18. **Comparator(s) / control / Reference standard:** [Exact comparator or MRS/CRS definitions]
19. **Types of study to be included:** [Eligible designs, single-gate vs two-gate rules, minimum sample size]
20. **Context:** [Clinical, community, or geographic/income setting]
21. **Main outcome(s):** [Primary outcome, exact definition, timing, effect metric or 2x2 DTA metrics]
22. **Additional outcome(s):** [Secondary outcomes, safety/AEFI, invalid/indeterminate rates]
23. **Data extraction (selection and coding):** [Dual independent screening/extraction, piloting on 3–5 studies, conflict resolution, author contact protocol, double-counting/cohort grouping]
24. **Risk of bias (quality) assessment:** [RoB 2 (+ cluster-RCT extension), ROBINS-I, NOS, QUADAS-2 (+ QUADAS-C), or CASP]
25. **Strategy for data synthesis:** [Criteria for meta-analysis vs narrative synthesis; effect scale, random-effects estimator (REML/DL + HKSJ) or bivariate/HSROC model for DTA; heterogeneity ($I^2$, $\tau^2$, $Q$ or coupled forest/SROC); publication bias (>=10 studies: Egger's/Peters' or Deeks' for DTA)]
26. **Analysis of subgroups or subsets:** [Pre-specified effect modifiers]
27. **Type and method of review:** [Systematic review / Diagnostic / Epidemiologic / Rapid / Scoping]
28. **Language:** [English; translations planned for non-English full texts]
29. **Country:** [Country of lead institution]
30. **Dissemination plans:** [Peer-reviewed journal, policy brief, open repository]
31. **Keywords:** [5–8 MeSH/free-text terms]
32. **Details of any existing review on same topic:** [Explain gap/update rationale]
33. **Current review status:** Ongoing / Not yet started
34. **Any additional information / PRISMA-P & PRISMA-S checks:** [Confirm protocol deviations will be documented]

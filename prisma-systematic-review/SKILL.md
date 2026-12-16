---
name: prisma-systematic-review
description: >
  Execute a PRISMA 2020-aligned systematic, diagnostic accuracy (DTA), qualitative (QES), scoping (PRISMA-ScR), rapid, or narrative review workflow. ALWAYS use this skill when the user asks to "do a systematic review", "conduct a literature review", "run a scoping review", "qualitative evidence synthesis", "thematic synthesis", "map the evidence", "synthesise the literature", "screen papers", "assess risk of bias", "QUADAS-2", "ROBINS-I", "CASP", "produce a PRISMA flow diagram", "rapid review", "narrative review", "quick evidence digest", or "background literature search". Phase 0 routes by review type: systematic/DTA/QES/scoping follow the full pipeline; rapid/narrative skip registration (Phase I.3), use single screener, quality flags instead of formal RoB, and narrative synthesis (Phase V.4). Produces validated PRISMA 2020 SVGs via scripts/prisma_flow.py (Phase VI). Integrates with Zotero, scientific-databases MCP, and my-professional-style.
---

# PRISMA 2020 Systematic Review Skill

A structured, reproducible pipeline for interventional, observational, diagnostic test accuracy (DTA), qualitative (QES), scoping, rapid, and narrative evidence synthesis.

**Reference:** Page MJ et al. (2021). PRISMA 2020 statement. *BMJ*, 372, n71. DOI: 10.1136/bmj.n71

---

## Skill Map

| What you need | Section / Resource |
|---|---|
| **Identify review type & lock pipeline** | **Phase 0: Routing (START HERE)** |
| Formulate question (PICOS/PIRD/PCC/SPIDER) & protocol | Phase I + `references/protocol-template.md` |
| Build search & query databases | Phase II + `scientific-literature` + `zotero-search` |
| Deduplicate & screen records | Phase III |
| Extract data & assess Risk of Bias | Phase IV + `references/extraction-form.md` + `references/rob-tools.md` |
| Synthesise results (meta-analysis / DTA / narrative) | Phase V |
| Validate counts & generate PRISMA 2020 SVG | Phase VI + `scripts/prisma_flow.py` + `references/prisma-flow-template.md` |
| Draft / audit manuscript reporting | Phase VII + `my-professional-style` |

---

## Phase 0: Review Mode Routing (START HERE)

Identify the review mode before running any downstream phase. Ask the user if unclear.

### 0.1 Route by Review Type

| Review type | Trigger phrases | Pipeline |
|---|---|---|
| **Systematic review (Interventional / Observational)** | "systematic review", "exhaustive search", "PROSPERO", "dual screening" | Full pipeline (Phases I to VII); PICOS + RoB 2 / ROBINS-I / NOS |
| **Systematic review (Diagnostic Accuracy / DTA)** | "diagnostic accuracy", "sensitivity and specificity", "QUADAS-2" | Full pipeline (Phases I to VII); PIRD + QUADAS-2 / QUADAS-C + bivariate/HSROC synthesis |
| **Qualitative Evidence Synthesis (QES)** | "qualitative synthesis", "thematic synthesis", "CASP", "barriers and facilitators" | Full pipeline (Phases I to VII); SPIDER/PICo + 10-item CASP + thematic synthesis (V.5) + GRADE-CERQual + ENTREQ |
| **Scoping review** | "scoping review", "map the evidence", "extent of literature" | Full pipeline (Phases I to VII); PCC + OSF protocol; skip formal RoB (IV.2) and meta-analysis (V.2); PRISMA-ScR |
| **Rapid review** | "rapid review", "quick synthesis", "evidence digest", "for policy", "field ops" | **Streamlined pipeline** (see 0.2) |
| **Narrative review** | "narrative review", "background search", "overview of evidence" | **Streamlined pipeline** (see 0.2) |

### 0.2 Streamlined Pipeline (Rapid and Narrative Reviews)

Apply these deviations explicitly and document them in the Methods section:
- **Skip Phase I.3** (PROSPERO/OSF registration); note this as a transparency limitation.
- **Single screener** throughout Phase III (10% second-reviewer spot-check optional); if a rapid-review or scoping screening cap is applied, log `deferred_by_cap` explicitly.
- **Skip Phase IV.2** (formal RoB 2 / ROBINS-I / NOS / QUADAS-2 / CASP); use a `quality_flag` (`High` / `Medium` / `Low` confidence) plus `quality_rationale` column in the extraction table.
- **Skip Phase V.2** (meta-analysis); use structured narrative synthesis (Phase V.4) only.
- **Skip Phase VII item-by-item PRISMA checklist**; report search strings, dates, screening counts, and limitations transparently.

### 0.3 Mandatory PRISMA 2020 Flow Diagram

Every end-to-end review (systematic, DTA, QES, scoping, rapid, or narrative) **must** produce a mathematically verified PRISMA 2020 flow diagram (`prisma_flow.svg`) via `scripts/prisma_flow.py` (see Phase VI). Adapt the counts honestly to match what was done (for example, recording `deferred_by_cap` or distinguishing full-text retrieval from abstract-only assessment). For mid-pipeline tasks where only Stage 2 summaries or extracted effect estimates are supplied without upstream search/screening counts, defer `prisma_flow.py` and insert explicit `[PLACEHOLDER]` counts rather than fabricating numbers. Embed as Figure 1 with caption: *"Figure 1. PRISMA 2020 flow diagram of study selection."*

---

## Phase I: Planning, Frameworks, and Protocol

### 1.1 Formulate the Question
- **Interventional / Observational:** **PICOS** (Population, Intervention/Exposure, Comparator, Outcomes, Study design).
- **Diagnostic Test Accuracy (DTA):** **PIRD** (Population, Index test, Reference standard, Diagnosis/Target condition + 2x2 TP/FP/FN/TN).
- **Scoping Reviews:** **PCC** (Population, Concept, Context).
- **Qualitative Evidence Synthesis (QES):** **SPIDER** (Sample, Phenomenon of Interest, Design, Evaluation, Research type) or **PICo** (Population, Phenomenon of Interest, Context).

Clarify undefined elements with the user before searching. For full PROSPERO/OSF registration fields (34-item template), read `references/protocol-template.md`.

### 1.2 Eligibility Criteria & Pre-Coded Exclusion Reasons
Define inclusion/exclusion criteria as a two-column table (**Include if** / **Exclude if**) and lock Stage 2 exclusion codes before screening (adapt comparator/design codes for PCC scoping or comparator-free QES per `references/protocol-template.md`):
- `A`: Wrong population or setting
- `B`: Wrong intervention, exposure, phenomenon, index test, or specimen
- `C`: Wrong or absent comparator / reference standard *(omit for single-arm, PCC, or QES)*
- `D`: Insufficient outcome, qualitative construct, or 2x2 data
- `E`: Wrong study design *(retain coupled HIA/counterfactual models when primary evidence in climate/policy scoping; in QES exclude quantitative-only surveys)*
- `F`: Follow-up or sampling timing below minimum threshold *(omit for cross-sectional QES/scoping)*
- `G`: Full text not available
- `H`: Duplicate or overlapping cohort subsumed by another included report
- `I`: Abstract-only / conference proceedings without sufficient methodological detail

### 1.3 Protocol Registration (Full Systematic / DTA / Scoping)
Register **before** conducting formal database searches:
- **PROSPERO** (clinical/DTA systematic reviews): `https://www.crd.york.ac.uk/prospero/`
- **OSF** (scoping or non-clinical reviews): `https://osf.io/`

---

## Phase II: Literature Search (Identification)

### 2.1 Hand Off to `zotero-search` and `scientific-literature`
Check the user's curated library first using `zotero-search`, then load `scientific-literature` and parallelise across the **`scientific-databases`** MCP server:
- `search_pubmed`: primary biomedical retrieval (MeSH + `[tiab]` Boolean)
- `search_europe_pmc`: structured field supplement (`TITLE:`, `ABSTRACT:`, `MESH:`)
- `search_openalex`: breadth, OA status, citation sorting, language filters (`language:pt|es`)
- `search_semantic_scholar` + `get_paper_citations`: TL;DR summaries + forward citation tracking
- `search_crossref` / `fetch_doi_metadata`: DOI/funder metadata verification
- `search_preprints` (`server="medrxiv"` or `"biorxiv"`): **Critical limitation:** filters **only by date window and category** (no keyword/text search); browse recent relevant categories and filter locally.
- `search_scielo_preprints`: cross-language Latin American preprints (pt/es/en).

**Regional coverage caveat:** **LILACS** (`bvsalud.org`) has no public API; never imply automated searches covered LILACS. Flag that manual searching on `bvsalud.org` is required for Latin American completeness, and supplement automated queries with Spanish/Portuguese synonyms in OpenAlex/Crossref where relevant.

### 2.2 Boolean Query Construction
- **Interventional/Observational:** Combine `(Population) AND (Intervention/Exposure)` blocks with `OR` inside blocks (MeSH + free-text synonyms). Add `(Comparator)` or `(Outcome)` blocks only when needed to bound scope; avoid `NOT` where possible.
- **DTA Reviews:** Combine `(Target Condition) AND (Population) AND (Index Test [+ Specimen])`. **Omit** DTA methodological filters (e.g. `"Sensitivity and Specificity"[MeSH Terms]`) and reference-standard blocks so sensitivity is not compromised.

### 2.3 Grey Literature & Reproducibility Log
Check ClinicalTrials.gov, WHO ICTRP (`trialsearch.who.int`), MSF Field Research (`fieldresearch.msf.org`), medRxiv/SciELO preprints, and backward/forward citation tracking. Record for every source: database/platform, exact search string/parameters, search date (`YYYY-MM-DD`), total hits, and records retrieved.

---

## Phase III: Screening & Selection

### 3.1 Deduplication & Cohort Grouping
Deduplicate in order: (1) exact **DOI**, (2) **PMID**, (3) normalised **Title + Year**. Report: `N raw records - N duplicates = N unique records`. Group multiple publications from the same trial or surveillance dataset under a shared `study_cohort_id` to prevent participant double-counting.

### 3.2 Stage 1 (Title/Abstract) & Stage 2 (Eligibility)
- **Stage 1:** Include if eligible or uncertain; exclude only when clearly ineligible. Over-inclusion at Stage 1 is resolved at Stage 2. Full systematic/DTA reviews require **dual independent screening** with third-reviewer/consensus resolution; rapid reviews use a single screener.
- **Stage 2:** Retrieve open-access full text (e.g., `convert_pubmed_ids` -> `get_pubmed_full_text` or `fetch_europe_pmc_fulltext`) for Stage 1 advances. Assign one primary exclusion code (`A`–`I`) to every excluded Stage 2 record.
- **Full-text vs abstract honesty:** Never claim full-text assessment for paywalled articles when only abstracts/metadata were accessible. Either classify unretrievable articles under `reports_not_retrieved` (when full text is strictly required, as in systematic reviews) or state the exact split (`N full texts retrieved; M structured abstracts/metadata assessed`) in both Methods and the PRISMA diagram.

---

## Phase IV: Data Extraction & Risk of Bias

### 4.1 Data Extraction
Read `references/extraction-form.md` for modular schemas covering Core metadata, Module 2A (Interventional/Continuous SMD/Cluster-RCTs), Module 2B (DTA 2x2 tables), and Module 2C (QES & Scoping Charting). Pilot on 3–5 studies. Always separate trial arms, denominator types (safety vs per-protocol), cluster-adjustment status (for cluster RCTs), and `study_cohort_id`.

### 4.2 Risk of Bias & GRADE / GRADE-CERQual Certainty
Read `references/rob-tools.md` for domain definitions, judgement scales, and certainty rules:
- **Systematic/DTA/QES:** Use **RoB 2** (+ cluster-RCT extension), **ROBINS-I** (5-level scale; GRADE starts High), **NOS**, **QUADAS-2** (+ **QUADAS-C**), or full **10-item CASP Qualitative** (with **GRADE-CERQual** for qualitative findings). Never exclude studies based on RoB/CASP alone; integrate into sensitivity analyses and certainty ratings.
- **Scoping/Rapid/Narrative:** Scoping skips formal RoB; rapid/narrative assign `quality_flag` (`High`, `Medium`, `Low`) + `quality_rationale`.

---

## Phase V: Synthesis

### 5.1 Narrative vs Quantitative Synthesis
State the justification in Methods. Proceed to meta-analysis only in full systematic/DTA reviews with >=3–4 sufficiently homogeneous studies (population, comparator/reference standard, outcome definition, and timepoint) without double-counting overlapping cohorts.

### 5.2 Quantitative Synthesis (Interventional / Observational)
- **Effect scale:** Pool on log scale for binary (`RR`, `OR`, prefer `RR` for common outcomes) and time-to-event (`HR`) ratios; use `MD` or `SMD` for continuous outcomes.
- **Model:** Prefer **inverse-variance random-effects** (REML or DerSimonian-Laird) whenever clinical or setting heterogeneity exists; apply **Hartung-Knapp-Sidik-Jonkman (HKSJ)** CIs when `k < 10` (and optionally as sensitivity at `k = 10`). Verify cluster RCTs account for clustering (design effect / ICC) before pooling.
- **Heterogeneity:** Report Cochran's `Q` (flag `p < 0.10`), `I²` (state whether REML $\tau^2$-based or Cochran $(Q-df)/Q$; <25% low, 25–50% moderate, >50% high, >75% very high), `τ²`, and a 95% prediction interval. Explore `I² > 50%` via pre-specified subgroup or sensitivity analyses.
- **Publication bias:** Funnel-plot asymmetry tests (**Egger's**, **Peters'**, **Harbord's**) require **`k >= 10` studies**; do **not** run formal Egger's regression when `k < 10` (note small-study power limits instead).
- **Tooling:** Use R (`meta`, `metafor`) when `Rscript` is available, or Python (`numpy`, `scipy`) for log-scale inverse-variance DL/REML/HKSJ pooling when R is unavailable.

### 5.3 Quantitative Synthesis (Diagnostic Test Accuracy)
Do **not** pool sensitivity and specificity separately with univariate `I²` or run Egger's test. Use **bivariate random-effects** or **HSROC** models (`mada`/`lme4` in R), coupled forest plots, SROC curves, and **Deeks' funnel asymmetry test** (`k >= 10`).

### 5.4 Narrative Synthesis (Quantitative Rapid / Heterogeneous Reviews)
Required for rapid/narrative reviews and heterogeneous quantitative systematic reviews: structure systematically by (1) direction of effect across independent cohorts, (2) vote-counting without double-counting linked reports, (3) effect magnitude ranges, and (4) pre-specified subgroup/modifier patterns.

### 5.5 Qualitative Synthesis (QES)
Use **Thomas & Harden thematic synthesis** (line-by-line coding, descriptive themes, analytical themes), **meta-ethnography**, or **best-fit framework synthesis**; do not substitute simple frequency vote-counting for thematic depth.

---

## Phase VI: PRISMA 2020 Flow Diagram (Mandatory)

Read `references/prisma-flow-template.md` and generate the diagram deterministically via `scripts/prisma_flow.py`:

```bash
python scripts/prisma_flow.py --template > counts.json
python scripts/prisma_flow.py --counts counts.json --check-only
python scripts/prisma_flow.py --counts counts.json --out prisma_flow.svg
```

- **Two-column separation:** Keep **Databases + Registers** (left track) separate from **Other methods** (citation searching, websites — right track). Never pool other-methods counts into left-track Title/Abstract screening unless explicitly documenting a custom adapted flow.
- **Audit mode:** If auditing flawed user-supplied counts, run `--allow-discrepancies` to render an annotated Signal Red audit box flagging every conservation mismatch (`D1`–`D3`) rather than silently inventing reconciled numbers.

---

## Phase VII: Manuscript Reporting & Style

- **Reporting Checklists:** Verify **PRISMA 2020** (Items 1–27), **PRISMA-ScR** (22 items for scoping), **PRISMA-DTA**, **PRISMA-P**, **PRISMA-S**, or **ENTREQ / eMERGe** (for QES) as applicable. Always flag missing exact search strings, exact search dates, individual full-text exclusion logs (Item 16b), RoB/CASP judgements *(exempt for scoping/rapid reviews)*, PROSPERO/OSF ID, protocol deviations, and COI/funding.
- **Formatting:** Load `my-professional-style` (`SKILL.md`). Use the **Publication variant** (sentence-case headings, standard academic typography/italics/bullets) for peer-reviewed manuscripts and preprints; use the **Full** or **Minimal** register (no em-dashes, UPPERCASE section headings, en-dash bullets) for internal/MSF briefs and rapid evidence syntheses.
- **File naming:** `[Org]_[Topic]_[ReviewType]_[Version].[ext]` (e.g., `MSF_DengueTAK003_RapidReview_v1.docx`).

---

## Reference & Script Inventory

- `scripts/prisma_flow.py` — PRISMA 2020 two-column arithmetic validator and deterministic SVG generator (`#C8102E`, `#2B2B2B`, `#F2F2F2`)
- `references/protocol-template.md` — PICOS/PIRD/PCC/SPIDER mapping, Stage 2 codes, and 34-field PROSPERO template
- `references/extraction-form.md` — Modular Core + Interventional/Continuous/Cluster-RCT + DTA 2x2 + QES/Scoping schemas
- `references/rob-tools.md` — RoB 2 (+ cluster-RCT), ROBINS-I (5-level scale), NOS, QUADAS-2/C, 10-item CASP, GRADE, and GRADE-CERQual
- `references/prisma-flow-template.md` — Two-column conservation equations, rapid-review adaptations, and CLI guide

---
name: evidence-distiller
description: Distill pre-selected scientific papers, clinical guidelines, technical chapters, or small clusters of PDFs (typically 1-10 sources) into a single canonical, citation-anchored evidence brief, then fan out cleanly into downstream derivatives (study guides, operational concept notes, M&E briefs, presentation outlines/decks, cross-language clinical briefs, or video lecture storyboards). Trigger whenever the user provides specific papers, PDFs, Drive docs, textbooks, or Notebooks and asks to distill, synthesize, extract key evidence, build a study guide, draft an operational concept note, turn a paper into slides or a lecture brief, or produce multiple outputs from the same source material. Do NOT trigger for formal literature searches or systematic/scoping/rapid reviews (use prisma-systematic-review), quick single-fact PDF lookups, or purely conceptual tutoring without source extraction (use learn).
---
# Evidence Distiller

Convert dense scientific papers, clinical guidelines, or technical chapters into one canonical, citation-anchored evidence brief, then transform that brief into one or more target deliverables without re-reading or losing numeric fidelity.

## When to Use

- The user provides one or more pre-selected PDFs, Drive documents, Notebooks, or pasted papers (typically 1 to 10 sources) and asks for a structured breakdown, study guide, operational concept note, briefing deck, or lecture foundation.
- The user wants multiple outputs from the same source (for example, a Markdown study guide plus a slide deck or video lecture storyboard).
- The user needs cross-language distillation (for example, extracting from English papers into a Brazilian Portuguese study guide or lecture brief, or vice versa).
- The user asks to synthesize 2 or more provided papers into a unified operational, clinical, or teaching artifact.

## When NOT to Use

- **Formal literature reviews:** Database searching, title/abstract screening, risk-of-bias tables, or PRISMA flow diagrams belong to `prisma-systematic-review`.
- **Quick factual lookups:** Answering a single targeted question about an attached PDF (for example, "What was the sample size in Table 2?") does not require a Canonical Evidence Brief.
- **Conceptual tutoring without extraction:** Explaining a standalone method or concept from scratch without distilling provided sources belongs to `learn`.

## Core Principle: Extract Once, Fan Out Cleanly

Never jump straight from a raw PDF into a slide deck, concept note, or video script. Direct single-pass conversion drops denominators, blurs causal estimands, and forces re-extraction whenever a second format is needed.

Always separate the workflow into two explicit stages:

1. **Stage 1 (Canonical Evidence Brief):** Build a compact, strictly source-grounded structured record of the evidence.
2. **Stage 2 (Derivative Fan-Out):** Transform the canonical brief into the requested output format(s), applying the matching register, language, and companion skills.

For short, single-paper chat-only replies, Stage 1 may be held internally. Whenever producing any standalone file deliverable (`.md`, `.docx`, `.pptx`, Google Doc/Slides) or working with 2+ sources or 2+ outputs, persist the Canonical Evidence Brief first (as a companion section or workspace scratchpad file) before generating derivatives so every downstream number traces back to a locked source record.

## Step 1: Ingest Sources and Build the Canonical Evidence Brief

Ingest all provided sources in full before extracting:

- **Workspace PDFs (long or scanned):** Extract text and tables programmatically rather than skimming abstracts or headers.
- **Google Drive files:** Read full document content or download for programmatic extraction.
- **Notebooks:** List sources and retrieve chunks covering methods, results, tables, and limitations before synthesizing.

Confirm scope in one short pass only if the target deliverable or language is genuinely ambiguous; otherwise infer from the prompt and proceed directly with sensible defaults.

Mark any absent required detail explicitly as `[Not reported in source]` instead of inferring or filling from memory. Select the matching schema variant below so non-empirical sources are not forced into empirical fields.

### Canonical Evidence Brief Schema

1. **Bibliographic and Scope Metadata** (all source types)
   - Full citation (authors, year, title, journal/publisher, DOI or URL if present).
   - Setting, population or domain, timeframe, and funding or institutional context.
   - Source type and evidence tier (for example, RCT, target trial emulation, observational cohort, systematic review, clinical guideline, methodological chapter).

2. **Core Frame** (choose variant by source type)
   - **Empirical Study:** Primary research question/policy problem; exposure/intervention, comparator, outcome(s), and follow-up horizon; analytical method or causal identification strategy (including key assumptions such as positivity, exchangeability, censoring handling, or model structure).
   - **Clinical Guideline / Policy Norm:** Clinical or policy scope, target population, eligibility/exclusion criteria, and guideline development framework (for example, GRADE, WHO, Conitec).
   - **Technical / Methodological Chapter:** Core problem or concept, formal definitions, governing assumptions, and prerequisites.

3. **Headline Evidence / Core Content** (choose variant by source type; anchor every item with a page, table, figure, or section locator)
   - **Empirical Study:** Exact point estimates, uncertainty intervals (95% CI, CrI, or IQR), sample sizes (`N` and subgroup `n`), denominators, and p-values verbatim from the source.
   - **Clinical Guideline / Policy Norm:** Core recommendations, strength of recommendation and certainty of evidence (for example, strong/conditional, high/moderate/low GRADE), clinical thresholds, and dosing or care algorithms.
   - **Technical / Methodological Chapter:** Key theorems, equations, estimators, or algorithms, plus worked examples and boundary conditions.

4. **Strengths, Limitations, and Critical Appraisal** (all source types)
   - Author-stated limitations plus critical appraisal flags (selection bias, unmeasured confounding, censoring magnitude, external validity, evidence gaps, or modeling sensitivity).
   - Note explicitly where conclusions are sensitive to assumptions, subgroup definitions, or local context.

5. **Operational and Public Health Implications** (all source types)
   - Feasibility, cost, equity, supply/delivery, or health-system constraints (especially for LMIC, MSF, or SUS contexts when relevant).
   - Actionable takeaways vs. open evidence gaps.

6. **Pedagogical Hooks and Conceptual Anchors** (all source types)
   - Core intuition, paradox, or mental model that makes the material click for learners or decision-makers.
   - Best visual representation for the central finding (comparison bar, flow diagram, DAG, equation breakdown, or summary table).

7. **Cross-Paper Reconciliation** (required when 2+ sources)
   Use this compact agreement matrix:

   | Source | Population & Setting | Design / Method | Headline Estimate / Recommendation | Direction & Key Caveat |
   | --- | --- | --- | --- | --- |
   | Author (Year) | ... | ... | ... | ... |

   Follow the matrix with three concise lines: **Key Divergences**, **Methodological Reasons for Divergence** (populations, endpoints, time horizons, or estimands), and **Governing Estimate / Guidance for the User's Context**.

## Step 2: Route to Target Derivative(s)

Select the matching output mode(s) based on the user's request. When producing formal documents, briefs, or decks, apply `my-professional-style` using the appropriate register (Full, Minimal, Ultraminimalist, or Publication).

### Mode A: Study Guide (`.md`)

- Organize around conceptual flow: Big Picture, Core Mechanism or Estimand, Quantitative Walkthrough (worked numbers from the brief), Critical Appraisal, Key Glossary, and 3 to 5 active-recall check questions with concise answers.
- Default to a downloadable `.md` file for full study guides (use inline chat only when the user asks for a quick in-chat summary). Match the requested language (`pt-BR` or `en`) and define technical acronyms on first use.

### Mode B: Operational Concept Note or M&E Brief

- Default to a Google Doc for collaborative policy or operational briefs unless `.docx` or `.md` is explicitly requested.
- Structure for field and policy decisions: Problem Statement, Evidence Rationale (citing exact numbers and populations), Target Population and Delivery Model, Operational Feasibility and Risks, and Proposed M&E Indicators (inputs, outputs, outcomes, data sources).
- Apply `my-professional-style` (Internal/Operational or Minimal register for reading documents).

### Mode C: Presentation Outline or Slide Deck

- Default to `.pptx` when the user asks for a PowerPoint or deck, or Google Slides when they ask for slides. Target 10 to 15 slides unless specified otherwise.
- Enforce one core idea per slide and map structured findings to native visual layouts rather than flat bullet walls: parallel pillars to a card grid, before/after or subgroup magnitudes to paired comparison bars, multiplicative relationships to an equation diagram, and benchmark numbers to a compact table.
- Include source, population, and timeframe captions on every data slide. Apply `my-professional-style` (Full or Academic/Teaching register; switch to in-room typography if presented live).

### Mode D: Video Lecture Storyboard Handoff

- Translate the canonical brief into a 3 to 5 act instructional arc with 4 to 14 candidate scenes, identifying for each scene the takeaway headline, recommended layout type, spoken-word-safe phrasing for numbers and symbols, and key visual cues.
- **Approval checkpoint:** Present the storyboard for user sign-off before handing off to `video-lecture` for `.wav` audio synthesis, unless the user explicitly requested the full end-to-end audio/video package in one pass.

### Mode E: Cross-Language or Bilingual Clinical / Policy Brief (`PT-BR` / `EN`)

- Default to a **single target-language adaptation** from a foreign-language source; produce a side-by-side dual-language document only when explicitly requested.
- Preserve every statistic, confidence interval, and caveat verbatim while adapting institutional and public health terminology to the target system (for example, SUS, Conitec, and UFRGS conventions in Brazilian Portuguese; MSF, WHO, and international journal conventions in English).

## Step 3: Verification Gate

Run these checks before delivering any output:

- **Numeric fidelity and arithmetic sanity:** Every percentage, rate, CI, sample size, and timeframe in the derivative matches the Canonical Evidence Brief and source text verbatim. Verify that subgroup `n` sums to `N`, percentages reconcile with numerators/denominators, and prose direction matches CI bounds.
- **No silent interpolation:** Missing required metrics are labeled `[Not reported in source]` rather than estimated or patched from general knowledge.
- **Context on every statistic:** Every figure carries its source, population, and timeframe.
- **Style and naming hygiene:** Defer typography, layout, and punctuation rules to `my-professional-style` rather than overriding them here. Use `[Organisation]_[Project-or-Topic]_[DocumentType]_[Version].[ext]` for standalone files (underscores only, no spaces; omit `[Organisation]_` when no organization applies).

## Gotchas

- **Summary bloat:** A canonical brief is a structured extraction ledger, not a prose rewrite of the paper. Keep each field tight so it can actually drive downstream formats.
- **Flattening disagreements:** When distilling 2 or more papers, never average or blend conflicting results into a smooth narrative. Surface the divergence explicitly in Section 7 and explain why it occurs (different populations, endpoints, or time horizons).
- **Abstract-only extraction:** Abstracts routinely omit denominators, censoring rates, and sensitivity analyses. Always inspect methods, tables, and limitation sections before finalizing Stage 1.
- **Premature formatting:** Do not style a deck or draft narration prose until Stage 1 numbers and limitations are locked. Fixing a misread denominator after generating slides or audio wastes an entire pass.

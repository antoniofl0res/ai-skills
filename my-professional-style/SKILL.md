---
name: my-professional-style
description: >-
  Apply the user's professional style guide when creating or formatting documents, presentations,
  or files. ALWAYS use for reports, briefs, one-pagers, slide decks, meeting materials, or formal
  .docx/.pdf/.pptx outputs (even if "style guide" isn't mentioned), or when asked to "make it look
  professional", "follow my style", "apply my branding", or "format this properly". Minimalist,
  credibility-first, monochromatic red, Helvetica Neue, white-background system; 4 registers: Full
  (default), Minimal ("minimal", "lighter", "airy", long-form reading/analytical reports),
  Ultraminimalist ("no colour", "black and grey only"), Publication ("manuscript", "submission",
  "preprint", "publication variant"). Never use non-Full for branded external output, live decks,
  or urgency-coded docs.
---
# Professional Style Guide

This skill governs the visual and editorial standards for all professional files:
reports, briefs, one-pagers, slide decks, meeting materials.

**Design philosophy: minimalist, clean, credibility-first.**

Four governing principles:
1. **Clarity over decoration:** every element must earn its place
2. **Consistency across formats:** same colour, font, and structural logic across DOCX, PDF, PPTX
3. **Red as a signal, not wallpaper:** the red family is for orientation and urgency only; never decorative fill
4. **White space is not wasted space:** generous margins communicate confidence

---

## Critical Defaults: Apply These First

Eleven rules sufficient for most outputs. Read the full sections below only when edge cases arise.

1. **Background**: content backgrounds are always white (`#FFFFFF`); Dark Grey (`#2B2B2B`) or Deep Crimson (`#4A0A18`) full-bleed grounds are permitted only on cover, section-divider, closing, and chrome-free focal slides
2. **Primary accent**: Signal Red `#C8102E`; structural roles only; max ~15% of any page or slide (~5% in the Minimal variant; see Minimal Variant)
3. **Body text**: Helvetica Neue 9–10 pt, Mid Grey `#5A5A5A`
4. **Headings**: Dark Grey `#2B2B2B`; section headings in UPPERCASE (sentence case in Publication variant; 4+ word exception in Minimal/Academic)
5. **Header bar**: choose variant by audience (see Header Variants below)
6. **Bullets**: en dash (–) in Signal Red; bullet body in Mid Grey
7. **Chart primary series**: Signal Red `#C8102E`; any chart with 3+ series must add a dash/shape secondary cue (see escape hatch for multi-hue analytical figures)
8. **Status semantics**: Deep Crimson = critical, Signal Red = alert, Muted Rose = flagged, Grey = OK/baseline
9. **Vivid Red `#D94055`**: interactive/hover states only; never use in print or static documents
10. **Palette is closed**: 14 named entries only for house chrome and 1–4 series house charts; never introduce new colours (see scientific multi-hue escape hatch under Charts & Data Visualisation)
11. **Register**: full system by default; switch to the Minimal variant for text-led reading documents, long-form analytical reports, or when the user asks for a lighter look; one notch further, switch to the Ultraminimalist variant when the user asks for the lightest possible house look or strictly black-and-grey output; switch to the Publication variant when preparing a plain, monochromatic manuscript for journal submission or preprint. Register exclusions (live decks, urgency-coded documents, and branded institutional one-pagers) take precedence over trigger words

---

## Colour Palette

The palette is monochromatic: all accent colours derive from the same red hue (H ≈ 350°),
differentiated by lightness and saturation. Neutrals are unchanged from the base system.

### Red Family

| Name | Hex | Role |
|---|---|---|
| Deep Crimson | `#4A0A18` | Critical alerts; urgent header variant; darkest chart series |
| Dark Red | `#8B0A1E` | Internal/operational header variant |
| Signal Red | `#C8102E` | **Brand anchor:** header bars, stub lintels, category pills, bullets, chart primary |
| Vivid Red | `#D94055` | Hover/active states in interactive contexts only; not for print |
| Muted Rose | `#C45C6E` | Academic/teaching header variant; desaturated secondary data series |
| Blush | `#E8929A` | Tertiary chart series; light-fill badge backgrounds |
| Pale Red | `#F8C8CE` | Text on red-filled backgrounds (e.g. header bar sub-label); light fills |
| Whisper | `#FDF0F1` | Very light section tints; hover backgrounds |

### Neutrals

| Name | Hex | Role |
|---|---|---|
| Dark Grey | `#2B2B2B` | All titles, headings, section labels |
| Mid Grey | `#5A5A5A` | Body text, captions, badge labels, subtitles |
| Muted Grey | `#767676` | Footers, secondary captions, chart source notes (4.54:1 on white; lightest WCAG AA neutral) |
| Light Grey | `#F2F2F2` | Card/section backgrounds, table row fills, callout boxes |
| Rule Grey | `#D0D0D0` | Divider lines, column rules, badge borders, table borders, chart reference lines |
| White | `#FFFFFF` | Page/slide backgrounds; text on red fills |

### Colour Rules

- Red fills must not cover more than ~15% of any page or slide (~5% in the Minimal variant). The budget governs header bars, stub lintels, pills, and synthesis-bar fills; chart series follow the chart series palette and are not counted against it
- Red must never be used for running body text
- Palette is closed for house chrome and 1–4 series house charts; do not introduce new colours outside the scientific multi-hue escape hatch
- All text/background combos must meet WCAG AA contrast (4.5:1 minimum)
- Never use pure black (`#000000`); use Dark Grey (`#2B2B2B`)
- No gradients, drop shadows, or glow effects
- Vivid Red (`#D94055`) is for interactive contexts only; never in print or static files
- When in doubt, default to Signal Red; use darker stops only when content warrants greater urgency

---

## Typography

**Font family:** Helvetica Neue is the brand and primary typeface. When Helvetica Neue is unavailable (e.g. on Windows build machines), the default pairing is Bahnschrift SemiBold for headings and Segoe UI for body, rather than falling back to Arial. Do not mix more than two typefaces in a single document.

### Document scale (DOCX / PDF — A4 or Letter)

| Role | Size | Weight | Colour | Case |
|---|---|---|---|---|
| Document title | 22 pt | Bold | Dark Grey | Sentence case |
| Section heading | 11 pt | Bold | Dark Grey | UPPERCASE |
| Sub-heading | 9 pt | Bold | Dark Grey | UPPERCASE |
| Body text | 9–10 pt | Regular | Mid Grey | Sentence case |
| Category tag / pill | 8.5 pt | Bold | White on Red | UPPERCASE |
| Badge / meta label | 7.5 pt | Regular | Mid Grey | Sentence case |
| Caption / footnote | 7.5 pt | Regular | Muted Grey `#767676` | Sentence case |
| Header bar subtitle | 8 pt | Regular | Pale Red | Sentence case |
| Footer text | 7 pt | Regular | Muted Grey `#767676` | Sentence case |

### Presentation scale (PPTX — 16:9 Widescreen)

| Role | Size | Weight | Colour | Case |
|---|---|---|---|---|
| Slide title | 28–32 pt | Bold | White on Red | Sentence case |
| Section label / tag | 10 pt | Bold | White on Red | UPPERCASE |
| Sub-heading | 14 pt | Bold | Dark Grey | Sentence case |
| Body text | 11 pt | Regular | Mid Grey | Sentence case |
| Callout / highlight | 11 pt | Bold | Signal Red | Sentence case |
| Caption / footnote | 8 pt | Regular | Muted Grey `#767676` | Sentence case |
| Speaker notes | 10 pt | Regular | Mid Grey | — |
| Footer | 8 pt | Regular | Muted Grey `#767676` | — |

**In-room delivery variant:** for decks presented live on a projected screen to a physical room
(rather than read on individual devices), raise floors to: body text 18–20 pt, slide titles
24–28 pt bold (keep to one line inside the header bar, or use the headerless title rule for
longer claim titles), table cells 14–16 pt, and captions/footers 12–14 pt. Anti-downgrade rule:
any text block of 25 characters or more outside a source/label cannot be styled at caption size
to bypass the body floor. Apply this variant whenever the user describes the deck as for a live
session, workshop, or in-person meeting rather than an emailed or self-read document.

**Typography rules:**
- Bold for structural emphasis (headings, tags); no italic body blocks or decorative italics
  (italics remain permitted for taxonomic binomials, statistical symbols, publication titles,
  non-English terms, and restrained inline emphasis)
- Avoid underline (implies hyperlink)
- Line spacing: 1.15× for body text; 1.0× for labels and tags
- Paragraph spacing: 6 pt after each paragraph
- Do not use more than two font weights on a single page or slide
- Do not stretch, condense, or skew any typeface

---

## Layout & Spacing

### Documents (A4 / Letter)
- Left/Right margins: 22 mm
- Top margin: 18 mm (content begins below header bar)
- Bottom margin: 14 mm (above footer)
- Header bar height: 18 mm
- Footer zone height: 10 mm
- Section card padding: 8 mm internal; 0 mm corner radius (square corners)
- Column gutter (2-col): 8 mm
- Space between cards: 6 mm

### Presentations (16:9 — 33.87 cm × 19.05 cm)
- Safe zone (all sides): 1.4 cm (40 pt)
- Header bar height: ~2.9 cm (~15% of slide height)
- Footer zone height: ~1.5 cm (~8% of slide height)
- Content block padding: 0.85 cm (24 pt) internal margin
- Column gutter (2-col): 0.85 cm

### Grid & Columns
- **Single column:** default for all document types
- **Two columns:** structured info cards (docs) or comparison slides (pptx); always separated by a 0.5 pt Rule Grey line
- **Three columns:** only for data-dense reference slides; never in documents
- **Tables:** always use Light Grey row fills; Rule Grey borders, 0.5 pt
- **Slide rhythm and chrome-free focal beats (pptx):** hold grid and element positions steady
  across direct comparisons or multi-step continuations, and vary layout when the slide's
  rhetorical function shifts. Every 4–5 slides, a deck may drop the 2.9 cm header bar for a
  chrome-free focal slide (single research question, hero statistic with source, pull quote,
  or full-width annotated chart/diagram) on White, Dark Grey, or Deep Crimson ground.

---

## Structural Elements

### Header Bar Variants (Documents & Presentations)

The header bar colour encodes audience and urgency. Choose one variant per document; do not mix within a document.

| Variant | Hex | Context |
|---|---|---|
| Formal / External | `#C8102E` Signal Red | External reports, publications, MSF formal output |
| Internal / Operational | `#8B0A1E` Dark Red | Internal briefs, field operational documents |
| Urgent / Alert | `#4A0A18` Deep Crimson | SITREPs, field alerts, critical notices |
| Academic / Teaching | `#C45C6E` Muted Rose | UFRGS materials, training content, lower-urgency register |

**Full-bleed caution:** Muted Rose reads as clouded or faint at full-bleed scale (section dividers,
cover slides, large fills). For those uses, prefer Signal Red (accents, dividers) or Deep Crimson
(full-bleed backgrounds) even in the Academic/Teaching register. Reserve Muted Rose for header bars,
thin accents, and secondary chart series, where its lower saturation is legible.

**Minimal variant:** when the Minimal register is selected, no header bar is drawn at all; use the text masthead specified in Minimal Variant. The same applies when the Ultraminimalist variant is selected (see Ultraminimalist Variant). In the Publication variant, omit both the header bar and masthead rule; use only a plain running short title suppressed on Page 1 (see Publication Variant).

**Header bar layout (all variants):**
Full-width rectangle, 18 mm tall (documents) or ~15% slide height (presentations), flush to top.
- Left: Organisation or author name; Helvetica-Bold 10 pt, White
- Right: Document context label; Helvetica 8 pt, Pale Red
- No logos or imagery inside the bar

### Cover Table of Contents

A sidebar rail on the cover or act-divider slides lists every section in a multi-act deck. Use only when the presentation has 3 or more distinct sections. For single-section or short decks, omit the rail entirely.

- Rail sits on the right or left edge of the slide. Fill matches the cover background: `#F2F2F2` Light Grey, `#2B2B2B` Dark Grey, or `#4A0A18` Deep Crimson.
- Each section appears as a short line: number + name. The active section is emphasised in `#C8102E` Signal Red on light backgrounds, or bold white on dark backgrounds. All other sections use a muted lower-contrast treatment.
- This rail can appear on the cover and on each act-divider slide. It does not duplicate or replace the Header Bar Variant colour coding. The header bar remains one variant per document.

### Section Cards (Documents)
Square-corner rectangle (0 mm radius), Light Grey (`#F2F2F2`) borderless fill, no stroke, no vertical left bar.
- Stub lintel: horizontal short rule in Signal Red, 10 mm wide × 2 pt (~0.7 mm) tall, flush with the left edge of the text block, 3 mm above the heading (no numeric index unless the content is genuinely sequential)
- Internal padding: 8 mm uniform internal margin (slightly extra bottom breath optional)
- One card per major content section
- Cross-format build note: HTML/CSS/WeasyPrint uses a flat `div` (`width: 10mm; height: 2pt;`); PPTX groups a small flat rectangle inside the card frame; DOCX (`python-docx`) uses a shaded table cell with a `10 mm`-wide top sub-cell carrying only a `2 pt` top border (avoid floating shapes that drift across page breaks)

### Timeline / Roadmap

Use for a sequence of dated milestones or phases, e.g. a product pipeline or rollout schedule. A horizontal centre line (`#D0D0D0`, 1 pt) with circular nodes (7–9 mm) spaced along it. Node fill colour drawn from severity/status pill stops: use Signal Red for near-term, Muted Rose for mid-term, Deep Crimson for past or urgent. Short dotted connector leaders (`#D0D0D0`, distinct from solid 0.5 pt dividers elsewhere, dotted exception justified as connector-only) run from a node up or down to a small callout card, alternating above/below the line to avoid collision. Each callout card is a compact Section Card: label + bold heading + 1–2 line body. May close with a full-width synthesis bar beneath (see Sandwich Synthesis Bars below).

### Mirrored Two-Track Paired-Column Layout

Two columns of equal width separated by the existing 0.5 pt Rule Grey divider (per Grid & Columns). Each column topped by its own small header bar (reuses Category Pill or a slim solid-fill strip, not a full Header Bar variant since "one variant per document" is reserved for the page header). Matched rows of cards run down each column in lockstep (same row height across both columns at each row index) so each left card visually pairs with its right counterpart. Example uses: problem/response, current-state/target-state, capability/discussion-prompt. Do not use when the two sides are not genuinely paired item-by-item; use a single column instead.

### Field-Labeled Comparison Card

A Section Card variant for comparing 2–4 entities side by side (e.g. countries, products, options) on the same set of fields. Header: small status dot (5 mm circle, colour from severity/status stops) + a coloured label pill (reuse Category Pills spec) on one line, then the entity's bold name below. Body: 2–4 internally labeled subsections, each: an UPPERCASE field label (use the guide's existing sub-heading UPPERCASE convention, not small caps) in Mid Grey, a thin Rule Grey divider beneath it, then 1–2 lines of body text.

### Category Pills / Tags

Pill colour encodes severity or status. Choose the appropriate stop:

| Pill type | Fill | Text | Case |
|---|---|---|---|
| CRITICAL | Deep Crimson `#4A0A18` | Pale Red `#F8C8CE` | UPPERCASE |
| ALERT | Signal Red `#C8102E` | White `#FFFFFF` | UPPERCASE |
| FLAGGED | Muted Rose `#C45C6E` | White `#FFFFFF` | UPPERCASE |
| OK / BASELINE | Light Grey `#F2F2F2` | Mid Grey `#5A5A5A` | UPPERCASE |
| CLOSED / INACTIVE | Dark Grey `#2B2B2B` | Light Grey `#F2F2F2` | UPPERCASE |

Pill geometry: rounded rectangle, 1.5 mm corner radius. Height: 7 mm. Width: auto-fit with 6 mm horizontal padding. Font: Helvetica-Bold 8.5 pt.

### Meta Badges (status, time, version)
Rounded rectangle, 1.5 mm corner radius, White fill, 0.7 pt Mid Grey stroke.
- Text: Helvetica 7.5 pt, Mid Grey
- Position: immediately to the right of a category pill when paired

### Divider Lines
- Colour: Rule Grey (`#D0D0D0`). Weight: 0.5 pt
- Uses: column separators, footer rule, between major page sections
- Never use 1 pt or heavier; never use black lines

### Footer (Documents)
0.5 pt Rule Grey line running full content width above footer text.
- Left: Author or organisation name | Document context
- Right: Document title or page number
- Font: Helvetica 7 pt, Muted Grey `#767676`

### Slide Footer (Presentations)
0.5 pt Rule Grey line above footer zone.
- Left: Event, project, or organisation name; Helvetica 8 pt, Muted Grey `#767676`
- Right: Slide number; Helvetica 8 pt, Muted Grey `#767676`

### Callout Boxes (both formats)
Square-corner rectangle (0 mm radius), borderless Light Grey (`#F2F2F2`) fill, no stroke, no vertical left bar.
- Stub lintel: horizontal short rule, 10 mm wide × 2 pt (~0.7 mm) tall, flush with the left edge of the text block, 3 mm above the functional tag (`Signal Red` `#C8102E` default)
- Functional tag: mandatory UPPERCASE label directly below the stub (`FINDING`, `RECOMMENDATION`, `ALERT`, `NOTE`, or `CRITICAL`; 7.5 pt bold matching severity stop); omit tags on non-alert descriptive cards
- Use sparingly for key takeaways, warnings, or critical data points
- Font: Helvetica-Bold 9 pt, Dark Grey for heading; Regular Mid Grey for body text
- For critical callouts: use Whisper (`#FDF0F1`) background with Deep Crimson (`#4A0A18`) stub lintel and tag
- Never use vertical left accent bars on callouts or cards (hallmark of templated AI output and loses semantic authority)
- Callout content must be self-contained and intelligible without external chat context. Avoid opaque session references (such as "the file uploaded earlier" or "our previous chat"); cite named studies, cohorts, datasets, and dates explicitly when anchoring a finding.

### Sandwich Synthesis Bars

A full-width variant of a Callout Box, not a separate component. Reuses Callout Box tag semantics (FINDING, RECOMMENDATION, ALERT, NOTE) and severity colour stops. Geometry: full slide/page width, no side margins, solid fill (not Light Grey with stub lintel). White or Pale Red text depending on fill darkness. Placement: above main content as a "key finding" framing, or below as a "so what / call to action" framing, or both bracketing one slide. Solid-fill full-width bar counts toward the existing "red fills must not cover more than ~15% of any page or slide" rule. Use sparingly; prefer Dark Grey or Light Grey fills with Signal Red text or stub lintel for most cases, reserving solid Signal Red or Deep Crimson fills for the rare highest-urgency case.

---

## Document Types

| Type | Format | When to use |
|---|---|---|
| One-pager | PDF | Quick briefings, meeting references, guidelines |
| Report / brief | DOCX | Multi-section analysis, written deliverables |
| Slide deck | PPTX | Presentations, workshops, meetings |
| Data summary | XLSX | Tabular data, trackers, structured outputs |
| Reference card | PDF | Field guides, checklists, quick-reference tools |
| Research / Markdown draft | MD | Protocols, systematic/scoping review drafts, study guides (when paired with Markdown-first skills) |

**Markdown-first compatibility:** when a companion research skill specifies Markdown (`.md`) as the primary output (e.g., `prisma-systematic-review`, `evidence-distiller`), apply only the editorial, casing, punctuation, citation, and file-naming rules here. Do not convert `.md` to `.docx` or `.pdf` unless the user explicitly requests those formats.

**Length guidelines:**
- One-pager: 1 page (strictly)
- Executive brief: 2–3 pages
- Full report: no limit, but each section starts on a new page (sections flow continuously in the Minimal, Ultraminimalist, and Publication variants; in the Publication variant, References start on a new page)
- Slide deck: 1 idea per slide; ~10–15 slides for a 15-min talk

---

## Bullet Points & Lists

- Bullet character: en dash (–) in Signal Red (Mid Grey in the Ultraminimalist variant; standard round bullet `•` in the Publication variant)
- Bullet text font: Helvetica Regular, Mid Grey
- Text indent: 4 mm from bullet character
- Spacing between items: 2 mm; between groups: 3 mm
- Maximum nesting depth: 2 levels (never 3 or more)
- Sub-bullet character: small red dot (·), indented 6 mm
- Numbered lists: reserved for sequential processes or ranked items
- Checklists: use ✓ (White on Signal Red) or ✗ (White on Deep Crimson) only when state carries meaning

**Do not:**
- Use standard round bullets (•) outside the Publication variant
- Use UPPERCASE text in bullet content
- Exceed 2 lines per bullet in presentations

---

## Tables

| Element | Specification |
|---|---|
| Header row | Signal Red fill, White text, Helvetica-Bold 9 pt |
| Data rows | Alternate White and Light Grey fills |
| Cell text | Helvetica Regular 9 pt, Dark Grey or Mid Grey |
| Borders | Rule Grey, 0.5 pt; no thick outer borders |
| Cell padding | 3 mm horizontal, 2 mm vertical |
| Alignment | Text left-aligned; numbers right-aligned |
| Caption | Above the table, Helvetica-Bold 8 pt, Dark Grey |

---

## Charts & Data Visualisation

### Scope: House Charts vs. Preserved Analytical Pipeline Figures

The series palette, `General Chart Rules`, and register-specific chart-recolor overrides (`Minimal`, `Ultraminimalist`) govern **newly generated house charts** only. Finalized figures already produced by a reproducible analytical pipeline (R `ggplot2`/`survminer`/`metafor`, Python `matplotlib`/`seaborn`, Stata, Julia, or `prisma_flow_svg.py`) are **exempt** from restyling, recoloring, and rebuilding as native charts: embed them as-is unless the user explicitly asks to restyle them (using SVG for Markdown/HTML/LaTeX or >=300 DPI PNG for DOCX/PPTX). Keep defect QA active: flag genuine rendering defects (clipped labels, overlapping text, illegible font size, <300 DPI in DOCX/PPTX) to fix in the source script rather than rebuilding inside the document.

### Series Palette (New House Charts)

The house chart palette is monochromatic. Use stops in order; do not skip entries.

| Series | Hex | Name |
|---|---|---|
| Primary | `#C8102E` | Signal Red |
| Secondary | `#4A0A18` | Deep Crimson |
| Tertiary | `#C45C6E` | Muted Rose |
| Quaternary | `#E8929A` | Blush |
| Reference / baseline | `#D0D0D0` | Rule Grey |

**Accessibility rule (mandatory for 3+ series):** Pair each red series with a distinct secondary visual cue. Use either dash pattern (solid / dashed / dotted / dash-dot) or marker shape (circle / square / triangle / diamond). Never rely on colour stop alone for series identification in print or export.

**Scientific multi-hue escape hatch:** For newly created research figures, a colorblind-safe palette (e.g., Okabe-Ito or Viridis) or domain-standard semantic encoding is permitted **only** under one of four triggers: (a) 5 or more unordered categorical series, (b) continuous or diverging scales (e.g., heatmaps, choropleths), (c) domain-standard semantic encodings (e.g., RoB 2 traffic lights), or (d) preserved pipeline/journal figures (above). Routine 1–4 series house charts must stay monochromatic red.

### General Chart Rules (New House Charts)
- Chart background: White or Light Grey; never coloured
- Gridlines: Rule Grey, 0.3 pt, horizontal only
- Axis labels: Helvetica 8 pt, Mid Grey
- Data labels (if shown): Helvetica-Bold 8 pt, matching series colour (Dark Grey in Minimal/Ultraminimalist)
- Chart title: Helvetica-Bold 10 pt, Dark Grey, above the chart
- Source / note: Helvetica 7 pt, Muted Grey `#767676`, below the chart

**Chart type selection:**
- Bar / column → comparisons between categories
- Line → trends over time
- Dot / scatter → correlations or distributions
- **Avoid:** 3D charts, pie charts with more than 4 segments, overlapping area charts

---

## Minimal Variant (Light Register)

A lighter expression of the same system, for outputs that are read rather than presented: internal memos and notes, analytical reports (including long-form external working papers), academic handouts, and long-form documents consumed on screen. It keeps the identity (white ground, Helvetica Neue, grey text hierarchy, Signal Red as the only working accent, closed palette) and removes the heavier chrome.

**Use it when:** the user asks for a lighter look ("minimal", "airy", "clean", "easy on the eye"); the document is text-led and longer than a one-pager; or the audience reads rather than scans.

**Exclusions take precedence over trigger words.** Do not use the Minimal variant for decks presented live, SITREPs or anything urgency-coded, or branded institutional one-pagers where the full system's structure aids scanning, even if a trigger word appears.

All editorial rules (casing, punctuation, em-dash ban, numbers, file naming) apply unchanged. Only the elements below change; everything else inherits the base system, with one general override: **in the Minimal variant, any base component that calls for filled pills, Section Cards, solid-fill bars, or header fills renders instead as plain white, text, and hairline rules with severity dots** (Sandwich Synthesis Bars use Light Grey or Whisper fill with Signal Red text, never solid red).

| Element | Base system | Minimal variant |
|---|---|---|
| Header (docs) | 18 mm full-bleed variant bar | Text masthead on the 18 mm top margin: organisation Helvetica-Bold 10 pt Dark Grey left, context label 8 pt Mid Grey right; 1 mm Signal Red rule across the full text column 3 mm below the masthead; content begins 6 mm below the rule |
| Red budget | max ~15% of page/slide | max ~5%: hairlines, bullets, key figures; governs fills only, chart series follow the chart palette |
| Section headings | UPPERCASE Dark Grey | Unchanged, but preceded by a 0.75 pt Signal Red rule, 4 mm long, 3 mm above the heading |
| Section cards | Square-corner Light Grey fill + 10 mm × 2 pt Signal Red stub lintel | Removed: plain text with 6 mm extra space above each section |
| Callouts | Square-corner Light Grey fill + 10 mm × 2 pt stub lintel + UPPERCASE tag | Whisper `#FDF0F1` fill, no stub lintel, 3 mm radius; UPPERCASE tag 7.5 pt Signal Red (FINDING / RECOMMENDATION / ALERT / NOTE per base severity semantics) |
| Category pills / meta badges | Filled pills + badges | Removed: status becomes a 2 mm dot followed by the UPPERCASE label in Mid Grey 7.5 pt. Dot colours: Deep Crimson = critical, Signal Red = alert, Muted Rose = flagged, Mid Grey = OK/baseline, Dark Grey = closed/inactive; never a Light Grey dot on white |
| Tables | Signal Red header fill, White text | White header row, Dark Grey Helvetica-Bold 9 pt, single 0.75 pt Signal Red rule below the header row only; data rows alternate White / Whisper `#FDF0F1`; all other borders Rule Grey 0.5 pt |
| Charts (new house charts only) | Series order: Signal Red, Deep Crimson, Muted Rose, Blush | For newly created house charts only, replace the base series order with Signal Red, Muted Rose, Blush, Rule Grey; do not use Deep Crimson as a chart series here; the 3+ series accessibility rule and scientific escape hatch apply; data labels are Dark Grey 8 pt, never Muted Rose, Blush, or Rule Grey (those stops fail AA contrast as text on white). Do not recolor preserved pipeline figures. |
| Deck title block (pptx) | White title 28–32 pt on red bar | Dark Grey 28–32 pt title in the top safe zone (1.4 cm); 1 mm Signal Red rule immediately beneath the title text; no red bar; section labels become Signal Red UPPERCASE 10 pt text |
| Body text (docs) | 9–10 pt, 1.15× line spacing | 10 pt, 1.3× line spacing, 8 pt space after paragraphs |
| Pagination (docs) | Each section starts on a new page | Continuous flow |
| Captions, footnotes, footers | 7–8 pt, Muted Grey `#767676` | Mid Grey `#5A5A5A`: this register is text-led, so small text holds higher contrast |
| Bullets | Red en dash | Unchanged (signature element) |

**Minimal does not mean sparse content:** the writing, quantification, sourcing, and accessibility rules are identical; only the visual weight drops.

**One notch further:** when the user wants the lightest register or strips colour entirely ("ultraminimalist", "no colour", "black and grey only"), apply the Ultraminimalist Variant (next section), which inherits Minimal and overrides the elements listed there.

---

## Ultraminimalist Variant (Lightest Register)

One notch below the Minimal variant: the same text-led register stripped of all colour and its
remaining chrome. The output uses the neutral scale only — Dark Grey, Mid Grey, Muted Grey,
Light Grey, Rule Grey, and White — with no red or any other hue anywhere. This overrides the
Minimal variant's "Signal Red as the only working accent" and its red en-dash bullet signature.

**Use it when:** the user asks for "ultraminimalist", the lightest possible look, or a strictly
monochrome output ("no colour", "black and grey only"), typically for text-led reading documents.

**Exclusions carry down:** never for live decks, SITREPs, or urgency-coded documents, where
colour carries state.

Everything inherits the Minimal variant (which inherits the base system) except:

| Element | Minimal variant | Ultraminimalist variant |
|---|---|---|
| Colour | Signal Red as the only working accent (max ~5%) | Monochrome: neutrals only; red budget is zero; Dark Grey `#2B2B2B` is the darkest stop (never pure black) |
| Masthead rule | 1 mm Signal Red rule under the text masthead | 0.5 pt Rule Grey hairline in its place |
| Section headings | Preceded by a 0.75 pt Signal Red rule | No rule; UPPERCASE Dark Grey; use ~16 pt space before section headings to mark section starts |
| Bullets | Red en dash (signature element) | En dash in Mid Grey |
| Callouts | Whisper `#FDF0F1` fill, UPPERCASE tag 7.5 pt Signal Red | No fill; 0.5 pt Rule Grey hairline above and below the callout; UPPERCASE tag bold Dark Grey 7.5 pt (severity is carried by the tag word alone: FINDING / RECOMMENDATION / ALERT / NOTE) |
| Status dots | 2 mm severity dots in red-family stops | Monochrome: 2 mm dots in Dark Grey, with the UPPERCASE label carrying the severity semantics |
| Tables | White header row with a Signal Red rule below; White / Whisper alternating rows | Booktabs style: 0.75 pt Rule Grey rule at the top of the table and below the header row, 0.5 pt Rule Grey rule at the bottom; no vertical borders, no inner row rules, no fills of any kind; numbers right-aligned |
| Pagination (docs) | Continuous flow | Continuous flow with no forced page breaks |
| Deck title block (pptx) | Dark Grey title with a 1 mm Signal Red rule beneath; Signal Red section labels | 0.5 pt Rule Grey hairline beneath the title; section labels Dark Grey UPPERCASE 10 pt |
| Charts (new house charts only) | Red series order with Muted Rose and Blush | Prefer no charts in this register; if a new house chart is created, use grey stops only (Dark Grey primary, Mid Grey, Light Grey, Rule Grey reference) with the 3+ series accessibility rule unchanged and Dark Grey data labels. Do not recolor preserved pipeline figures. |

Sandwich synthesis bars, if used, take a Light Grey fill with Dark Grey text and a 0.5 pt Rule
Grey hairline above and below. Typographic scale, spacing, masthead and footer structure, and
all editorial rules are unchanged from the Minimal variant. **Ultraminimalist does not mean
sparse content:** the writing, quantification, sourcing, and accessibility rules are identical;
only colour and chrome drop.

---

## Publication Variant (Manuscript Submission Register)

A plain, strictly monochromatic register designed specifically for peer-reviewed journal
manuscript submissions, preprints, and academic drafts (DOCX only; PDF only as a review
proof). Whereas the Ultraminimalist variant strips colour while retaining the house masthead
and editorial restrictions, the Publication variant conforms to standard biomedical and public
health journal submission formatting so drafts can go straight into editorial portals without
re-styling.

**Use it when:** the user asks for a "manuscript", "submission", "journal submission", "for
submission", "publication variant", or "preprint", or explicitly requests a plain,
monochromatic manuscript layout.

**Exclusions:** never use the Publication variant for branded MSF/institutional reports,
operational briefs, SITREPs, slide decks, or one-pagers (use the Full or Minimal registers).

Everything is plain, neutral monochrome for manuscript typography, rules, and tables (`#1A1A1A` primary text/headings; `#4A4A4A` / `#666666` muted grey only for metadata and running header/footer; zero colour, zero fills, zero decorative rules). Embedded figures produced by the research pipeline may retain colorblind-safe or semantic palettes per the scientific multi-hue escape hatch. Overrides relative to the Ultraminimalist variant:

| Element | Ultraminimalist variant | Publication variant |
|---|---|---|
| Audience / purpose | House text-led reading documents | Peer-reviewed journal submissions and preprints (DOCX) |
| Colour & fills | Neutral palette (`#2B2B2B`, `#5A5A5A`, `#767676`, `#F2F2F2`, `#D0D0D0`); Light Grey synthesis fills allowed | Strictly monochrome for text, rules, and tables (`#1A1A1A` primary; `#4A4A4A` / `#666666` muted header/footer/meta); zero fills, shading, or borders. Pipeline figures follow the escape hatch. |
| Margins (A4 / Letter) | 22 mm left/right; 18 mm top; 14 mm bottom | 25.4 mm (1 inch) on all four sides |
| Typography & spacing | Bahnschrift SemiBold + Segoe UI (or Helvetica Neue); 10 pt body, 1.3× line spacing, 8 pt after | `Segoe UI 11 pt` body (or `Times New Roman 12 pt` when a target journal specifies serif); **1.5× line spacing** (`2.0×` if requested by journal), left-aligned (ragged right), 6 pt after; Title 15 pt bold, H1 12 pt bold, H2 11 pt bold |
| Heading casing | UPPERCASE Dark Grey | **Sentence case** for Title, H1, and H2 (preserving acronyms and proper nouns) |
| Italics & punctuation | House ban on em-dashes and decorative italics stands (scholarly italics permitted) | **Scholarly typography restored:** italics permitted for journal/book titles, taxonomic binomials, and manuscript emphasis; standard manuscript punctuation permitted |
| Header & footer | Text masthead + 0.5 pt Rule Grey hairline; footer with 0.5 pt top rule | No masthead and no horizontal rules; plain right-aligned running short title in header (`9 pt` `#666666`, suppressed on Page 1 via `titlePage`); plain footer (`8.5 pt` `#666666`) with version/date left and `Page X of Y` right |
| Title block & metadata | Minimal status dot + title | Plain italic article-type label (`Narrative review`, `Original article`), sentence-case title, and document metadata (add `Authors / Affiliations` only if provided or requested) |
| Pagination | Continuous flow throughout | Abstract and Keywords flow into Section 1 continuously (or Page 1 title block if author list is included); body sections flow continuously with `keepNext`; **References start on a new page** |
| Bullets | Mid Grey en dash (`–`) | Standard round bullet (`•`) with clean hanging indent |
| Tables & figures | Booktabs style with `#D0D0D0` rules | Academic booktabs (`0.75 pt` top and header-bottom rules, `0.5 pt` bottom rule in `#1A1A1A`/`#666666`, no fills, no vertical borders); plain bold caption above table |
| References | Standard house list | Vancouver numbered bibliography (or target journal style) at `10 pt`, `1.15×` line spacing, hanging indent (`480` DXA) |

---

## Imagery & Iconography

**Icons:** Simple, consistent line-weight set (e.g. Feather or Material Symbols). Single colour: Dark Grey or Signal Red. No filled/solid decorative icons. Size: 16–20 pt in documents, 24–32 pt in presentations.

**Photography:** Apply subtle Mid Grey overlay (40% opacity) to harmonise with palette. Avoid brightly coloured or heavily filtered images. No generic stock business photography. Prefer documentary or reportage aesthetics: images that establish context, show operational reality, or ground a claim. When human subjects appear, composition must preserve dignity and specificity. No staged imagery. No aspirational or abstract stock. Photography must never occlude header bars, titles, or other structural text. A full-bleed photo requires both the existing Mid Grey 40% overlay AND explicit z-ordering beneath all text and chrome layers. Treat any occlusion of legible text as a defect requiring the image be resized, cropped, or the overlay strengthened.

**No text inside images & framing:** do not paste screenshots of charts, scanned book figures, or ad-hoc web raster diagrams into slides or reports; rebuild those as native charts, diagrams, or tables. **Exceptions:** (1) primary archival documents when the document itself is the subject (e.g. a historical map, title page, or archival form); (2) finalized analytical figures generated by a reproducible research pipeline (R, Python, Stata, Julia, or `prisma_flow_svg.py` outputs such as forest plots, survival/competing-risk curves, DAGs, PRISMA diagrams, and simulation plots) — embed as SVG for Markdown/HTML/LaTeX or >=300 DPI PNG for DOCX/PPTX without rerendering or restyling unless the user asks. Do not repeat the same photograph across multiple slides, and never crop human portraits into narrow horizontal or vertical strips.

**Diagrams & process flows (new house diagrams):**
- Boxes: Light Grey fill, 2 mm corner radius, no stroke or Rule Grey stroke
- Arrows: Signal Red, 1.5 pt, no decorative arrowheads
- Labels: Helvetica 9 pt, Dark Grey

**Visual register: governing principles**

Every visual element must carry information. Decoration that does not encode meaning is removed.

- **Operational grounding:** prefer maps, timelines, flowcharts, and data tables over illustrative or conceptual graphics. If a visual cannot be captioned with a specific claim, it does not belong.
- **Data as evidence:** every chart, figure, or data point must display its source, time reference, and population in a caption or footnote. Decontextualised statistics are not permitted.
- **No decorative flourishes:** no icon clusters used as visual texture, no gradient blobs, no abstract geometric backgrounds, no purely ornamental dividers. White space performs this function instead.
- **Callout boxes encode urgency:** label callouts with a functional tag (FINDING, RECOMMENDATION, ALERT, NOTE) rather than generic language such as "key takeaway." Tag choice must match the severity semantics defined in the Category Pills table.
- **Infographics:** acceptable only when data complexity justifies them. Must follow the chart series palette and accessibility rules. Never use infographics as substitutes for well-structured prose and a simple table.

**Bullets versus infographics**

A content slide is a candidate for conversion from bullets into a native shape-based layout when
the underlying content has structure a bullet list flattens: parallel categories, a before/after
contrast, a composite or multiplicative relationship, or a small reference table. Recognise these
patterns and use the matching native layout instead of bulleting them:

- Parallel categorical content (e.g. four propositions, four pillars) -> a card grid (2x2 or 1x4),
  square-corner Light Grey fill, 10 mm × 2 pt Signal Red stub lintel above each heading (no vertical left bar; no numeric index unless the items are sequential)
- Before/after or magnitude contrasts (e.g. a metric widening under a stricter assumption) -> 
  paired comparison bars sized to the real values, not decorative
- Composite or multiplicative relationships (e.g. coverage x reach = impact) -> an equation-style
  diagram: boxed terms connected by operator glyphs
- Small reference or benchmark data -> an embedded table within the content area, not a bullet list

Bullets remain correct for sequential, narrative, or genuinely flat content (a list of prompts, a
set of independent action items). Convert only when the content's own structure calls for it; do
not infographic-ify content that is just a flat list.

---

## Tone & Editorial Rules

**Casing conventions:**

The table below is authoritative. When generating or editing any text, verify each element against it before output. Resolve all conflicts in favour of this table, not the typography scale tables.

| Element | Case | Examples |
|---|---|---|
| Document title | Sentence case | "Field brief on LA ART rollout" |
| Slide title | Sentence case | "Access gaps in sub-Saharan Africa" |
| Section heading | UPPERCASE | "CLINICAL FINDINGS" |
| Sub-heading | UPPERCASE | "DOSING SCHEDULE" |
| Body text | Sentence case | "Uptake increased by 34% across sites." |
| Bullets | Sentence case | "Three sites reported stock-outs." |
| Captions and footnotes | Sentence case | "Source: CARES trial, 2024." |
| Category tags and pills | UPPERCASE | ALERT, CRITICAL, FLAGGED |
| Badge and meta labels | Sentence case | "Version 2, June 2025" |
| Header bar subtitle | Sentence case | "Southern Africa Medical Unit" |
| Footer text | Sentence case | "MSF SAMU | Internal brief" |

Note: UPPERCASE in section and sub-headings applies to the heading label only, never to running body text that follows it. **Publication variant override:** use sentence case for all section headings and sub-headings in the Publication variant.
**Long-heading exception (Minimal and Academic):** keep UPPERCASE for short structural labels (1–3 words), tags, and pills; sentence case is permitted for longer descriptive headings or sub-headings (4+ words) where ALL CAPS reduces readability.

---

**Punctuation rules:**

**No em-dashes (Full, Minimal, and Ultraminimalist variants).** The em-dash (`—`) is not used anywhere in newly drafted prose in those registers. Replace it as follows:

| Em-dash function | Replacement |
|---|---|
| Introducing a consequence or elaboration | Colon (`:`) |
| Connecting two related clauses | Semicolon (`;`) |
| Parenthetical insertion | Comma pair or parentheses |
| Abrupt break or contrast | Restructure the sentence |

**En-dash exception:** the en dash (`–`) is permitted (1) as the bullet list character, rendered in Signal Red (Mid Grey in the Ultraminimalist variant), (2) in numeric, date, and page ranges (`1.2–3.4`, `2015–2026`, `467–473`), and (3) in eponymous compound names (`Aalen–Johansen`, `Kaplan–Meier`, `Hartung–Knapp`, `Phipson–Smyth`).

**Publication variant punctuation & italics:** standard academic typography (italics for journal/book titles and taxonomic names, standard round bullets `•`, and standard manuscript punctuation) is permitted in the Publication variant.

---

**Headers and footnotes:**
- Keep header bar labels and footer text factual and informational: organisation name, document type, date, version, audience
- No grandiose claims, taglines, or hyperbolic language in any header or footer element
- Footnotes state the source, date, and population of a claim; they do not editorialise or amplify it
- Avoid superlatives ("groundbreaking", "unprecedented", "transformative") in any structural label

**Writing style:**
- **Verbatim mode:** when the user supplies finalized, co-authored, institutional, or quoted text to format without rewriting, preserve wording verbatim; apply visual styling and layout only, and flag editorial conflicts (such as em-dashes or typos) as notes rather than silently editing.
- Be direct and specific; avoid filler phrases ("It is important to note…", "It should be noted that…")
- Use active voice wherever possible
- Define acronyms on first use; spell out in titles
- Quantify wherever possible ("increased by 34%" not "increased significantly")
- Every sentence must carry a claim, a figure, or an instruction. Remove sentences that only restate what a heading already says.
- Prefer short paragraphs (3–4 sentences maximum) and clear topic sentences
- Questions work well to frame analytical sections, but must be answered within the same section

**Pre-delivery visual QA (slides and formatted outputs):**
- Never claim visual quality passed unless rendered pages or slides were actually inspected; if no visual inspection ran, state that explicitly.
- Log review findings only as concrete defects (text overlap, clipped portraits, illegible labels, <300 DPI raster in DOCX/PPTX, text inside ad-hoc pasted screenshots/diagrams, header overflow, decorative vertical left accent bars on cards or callouts); avoid empty adjectives ("clean", "modern", "elegant"). Do **not** flag axis labels, annotations, or risk tables inside exempted pipeline-generated analytical figures or archival primary documents as "text inside images".
- When build scripts are used, lint mechanically for banned punctuation (em-dashes) and superlatives in newly drafted body prose only; exclude verbatim quotes, bibliography/reference entries, URLs, and code blocks.

**Numbers:**
- Spell out one through nine in running prose; use numerals for 10 and above
- **Scientific / quantitative exceptions (always use numerals):** values paired with units (`5 mg/kg`, `7-year`), statistical symbols (`k = 3`, `n = 4`, `p < 0.05`), table/figure/section callouts (`Figure 1`, `Table 2`), and mixed-magnitude comparisons in the same clause (`3 of 42 sites`)
- English documents: comma as thousands separator (`1,000` / `10,500`) and decimal point (`3.5`). Brazilian Portuguese (`pt-BR`) documents: follow ABNT/UFRGS/SUS locale conventions (decimal comma `3,5`, period or thin-space thousands separator `1.000`)
- Percentages: always use % symbol, no space: 34%

---

## File Naming Convention

**Pattern:** `[Organisation]_[Project-or-Topic]_[DocumentType]_[Version].[ext]` (omit `[Organisation]_` when no institutional affiliation applies)

**Examples:**
- `MSF_LAPrep_PresentationGuidelines_v1.pdf`
- `MSF_AnnualReport_ExecutiveSummary_v2.docx`
- `UFRGS_Simulacao_CapituloTemplate_v1.docx`
- `Global_HIV_Histo_SystematicReview_Draft_v1.md`

**Rules:**
- No spaces; underscores only
- Version format: v1, v2, v3 (not v1.0 or 1.0)
- Date stamp when version alone is insufficient: YYYYMMDD suffix
- Draft files: append `_DRAFT` before the extension

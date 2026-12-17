# PRISMA 2020 Flow Diagram Specification

Follow Page MJ et al. (2021), *BMJ* 372:n71. Use the bundled deterministic generator (`scripts/prisma_flow.py`) instead of hand-coding raw SVG coordinates whenever possible.

---

## 1. Two-Column Structure & Arithmetic Invariants

PRISMA 2020 separates **databases and registers** (left track) from **other methods** (citation searching, websites, organisations — right track). **Do not merge "other methods" records into left-track Title/Abstract screening** unless explicitly documenting a custom adapted single-track workflow.

### Left Track (Databases & Registers)
1. `Databases + Registers` identified = total raw records retrieved across bibliographic databases and trial registers.
2. `Records removed before screening` = `duplicates` + `automation_ineligible` + `other_reasons` + (`deferred_by_cap` for rapid reviews).
3. **Invariant 1:** `records_screened == (Databases + Registers) - removed_before_screening`
4. **Invariant 2:** `reports_sought_db == records_screened - records_excluded_ta`
5. **Invariant 3:** `reports_assessed_db == reports_sought_db - reports_not_retrieved_db`
6. **Invariant 4:** `sum(reports_excluded_db_reasons) == reports_excluded_db_total`
7. **Invariant 5:** `reports_included_db == reports_assessed_db - reports_excluded_db_total`

### Right Track (Other Methods — when enabled)
8. `reports_sought_other` = records identified via citation chasing, websites, or organisations.
9. **Invariant 6:** `reports_assessed_other == reports_sought_other - reports_not_retrieved_other`
10. **Invariant 7:** `reports_included_other == reports_assessed_other - sum(reports_excluded_other_reasons)`

### Included (Merged)
11. **Invariant 8:** `reports_included == reports_included_db + reports_included_other`
12. `studies_included <= reports_included` (one study may have multiple linked reports; state cohort grouping explicitly).
13. If quantitative synthesis is performed, `studies_meta_analysis <= studies_included` (explain any unpooled studies).

---

## 2. Adapting for Rapid, Scoping, Narrative, and Mid-Pipeline Tasks

- **Honest full-text vs abstract accounting:** Do not label abstract-only assessments as "full-text retrieved." Either record paywalled items under `reports_not_retrieved_db` (if full text was required and unavailable) or note explicitly in the Eligibility box how many had full text retrieved vs structured abstract/metadata assessed.
- **Screening cap:** If a rapid review or capped scoping evidence map limits screening (e.g., top 20–25 deduplicated records), record the deferred count under `removed_before_screening.deferred_by_cap` so the identification-to-screening arithmetic remains exact.
- **No other methods:** Set `other_methods.enabled = false` to render a clean single-track diagram.
- **Narrative reviews:** Do **not** fabricate a faux-systematic PRISMA 2020 diagram if no structured search and screening occurred (document methods transparently per **SANRA** instead). Generate a diagram *only* when structured screening counts were tracked.
- **Plain-English exclusion labels:** Put concise plain-English reasons in `reports_excluded_db_reasons` (`label` or `reason`) without `Code A:`–`Code I:` prefixes in the rendered SVG.
- **Mid-pipeline / partial tasks:** If only downstream extracted data or Stage 2 summaries are supplied without search/screening counts, do not fabricate counts; defer `scripts/prisma_flow.py` until screening counts exist.

---

## 3. Style Registers & CLI Usage

Supports two visual registers aligned with `my-professional-style`:
- **`--style full` (default):** Signal Red `#C8102E` borders/arrows/sidebars, Dark Grey `#2B2B2B` text, Light Grey `#F2F2F2` fills (exclusion boxes `#FFFFFF`), Whisper `#FDF0F1` / Dark Red `#8B0A1E` audit flag box.
- **`--style publication`:** Strictly monochrome (`#1A1A1A` strokes/arrows/text, `#FFFFFF` fills, `#4A4A4A` muted subtitles) for peer-reviewed manuscript submissions.

### Generate & Validate via CLI
```bash
# 1. Print JSON schema template
python scripts/prisma_flow.py --template > counts.json

# 2. Validate arithmetic only
python scripts/prisma_flow.py --counts counts.json --check-only

# 3. Generate validated SVG (full register or monochrome publication register)
python scripts/prisma_flow.py --counts counts.json --out prisma_flow.svg --style full
python scripts/prisma_flow.py --counts counts.json --out prisma_flow_pub.svg --style publication

# 4. Audit mode (renders Signal Red flag box if counts have discrepancies)
python scripts/prisma_flow.py --counts counts.json --out prisma_flow_audit.svg --allow-discrepancies
```

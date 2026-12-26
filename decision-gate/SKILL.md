---
name: decision-gate
description: Batch-screen, classify, or triage >10 items (papers, emails, PDFs, images, CSV/JSON rows) using gemini-decision-2 calibrated probabilities (0 output tokens) and 3-way routing via scripts/decide.py.
---

# Decision gate

Use this skill for high-volume, closed-ended classification, screening, or routing (>10 items) before calling generative LLMs. It runs `gemini-decision-2` via the zero-dependency Python CLI at `C:\Users\Antonio Flores\.claude\skills\decision-gate\scripts\decide.py` (**0 output tokens**, ~\$0.10 / 1M input tokens, ~500 ms/item in parallel).

Execute `scripts/decide.py` directly — do not read its source into context unless debugging.

## Commands

```powershell
$dg = "C:\Users\Antonio Flores\.claude\skills\decision-gate\scripts\decide.py"

# 1. List bundled rubric presets
python $dg presets

# 2. Batch-screen JSON, JSONL, CSV, or stdin records
python $dg batch -i items.json --preset emails --out-json triaged.json --out-csv triaged.csv --summary
python $dg batch -i papers.json --preset literature --noul "is_ahd=Does this study advanced HIV disease?" --summary
python $dg batch -i rows.csv --questions rubric.json --fields title,abstract --dry-run

# 3. Screen multimodal local files (PDFs, images, audio, video)
python $dg files "C:\path\to\pdfs" --preset pdf_triage --resolution medium --recursive --out-csv pdfs.csv --summary
python $dg files report.pdf --questions stage2_rubric.json --context "Apply protocol v2 eligibility criteria."

# 4. Single item sanity check
python $dg one --text "The patient presented with CD4 42 cells/uL." --noul "is_ahd=Indicates advanced HIV disease?"
python $dg one --file scan.png --resolution ultra_high --noul "is_readable=Is the text clearly legible?"
```

## Bundled presets

| Preset | Input format | Questions | Routes |
| :--- | :--- | :--- | :--- |
| `literature` | JSON/CSV/JSONL paper records | `matches_topic` (`noul`), `study_design` (`choice`), `relevance` (`score`) | `AUTO-INCLUDE` / `HUMAN-REVIEW` / `AUTO-EXCLUDE` |
| `emails` | `Get-EmailDigest.ps1` JSON (`Emails` array; `Sent Items` auto-bypass as `SENT-KEEP`) | `needs_action` (`noul`), `is_time_sensitive` (`noul`), `bucket` (`choice`), `priority` (`score`) | `URGENT-ACTION` / `ACTION` / `HUMAN-CHECK` / `FYI-OR-NOISE` |
| `pdf_triage` | Local PDFs via `files` subcommand | `is_own_working_doc` (`noul`), `doc_type` (`choice`), `substantive_value` (`score`) | `KEEP-CORE` / `HUMAN-REVIEW` / `LOW-PRIORITY` |

Pass `--questions <file.json>` for custom rubrics (optional top-level `records_key`, `format_fields`, `bypass_if`, `routing`, and `questions`), or add ad-hoc binary checks with repeatable `--noul "key=instruction"`. Note that `choice` uses `"criteria": {"label": "desc"}` while `score` uses `"criteria": ["level 0", "level 1", ...]`.

## Verified API rules and gotchas

- Endpoint and auth: `POST https://generativelanguage.googleapis.com/v1beta/decisions` with header `x-goog-api-key` from `$GEMINI_API_KEY`.
- `gemini-decision-2` calibration: `noul` spans `[0, 1]` (not `gemini-decision-1`'s `[0.01, 0.99]`); `score` `confidence` measures clustering spread around `score` (not `max(probabilities)`).
- Multimodal resolution: `ultra_high` is **image-only**. `decide.py` automatically clamps `ultra_high` to `high` for PDFs and video (and omits `resolution` for audio) to prevent HTTP 400 errors. Inline file cap is 14 MB.
- Two-stage enrichment rule: auto-act on high-confidence extremes and enrich missing metadata (e.g., fetch missing abstracts or full texts) **only** for `HUMAN-REVIEW` items, then re-score.
- Negative boundary: do **not** use `decision-gate` for open-ended summarization, drafting, free-text extraction, or coding (`gemini-decision-2` emits zero text tokens).

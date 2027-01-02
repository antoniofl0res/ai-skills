# AI Skills

A personal library of **32 modular AI agent skills** designed for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and [Antigravity](https://antigravity.google/), covering scientific literature synthesis, global health data APIs, document and video production, multi-engine orchestration, and workflow automation.

Each skill lives in its own directory with a `SKILL.md` specification (YAML frontmatter + instructions) and, where applicable, bundled `scripts/` and `references/`.

---

## Repository Structure

```text
ai-skills/
├── <skill-name>/
│   ├── SKILL.md            # Trigger description, workflow rules, and usage guide
│   ├── scripts/            # Optional CLI utilities (Python / PowerShell)
│   └── references/         # Optional schemas, API catalogs, or deep-dive guides
├── .gitattributes          # LF line-ending normalization
├── .gitignore
└── README.md
```

---

## Skills Catalog

### Research, Literature & Global Health Data

| Skill | Description | Bundled Assets |
| :--- | :--- | :--- |
| [`prisma-systematic-review`](prisma-systematic-review/SKILL.md) | PRISMA 2020-aligned systematic, DTA, qualitative (QES), scoping, rapid, and narrative review pipeline with deterministic SVG flow diagrams. | `scripts/prisma_flow.py`, `references/protocol-template.md`, `references/extraction-form.md`, `references/rob-tools.md`, `references/prisma-flow-template.md` |
| [`scientific-literature`](scientific-literature/SKILL.md) | Multi-database literature search orchestration via the `scientific-databases` MCP server (PubMed, Crossref, Europe PMC, OpenAlex, Semantic Scholar, bioRxiv/medRxiv, SciELO Preprints). | `scripts/lit_search.py`, `scripts/lit_screen.py` |
| [`pubmed-websearch-retrieval`](pubmed-websearch-retrieval/SKILL.md) | Date-verified biomedical and clinical literature retrieval combining PubMed MCP, Zotero, and WebSearch. | — |
| [`zotero-search`](zotero-search/SKILL.md) | Search a personal Zotero library via Zotero MCP with Vancouver-style citation formatting and PubMed fallback. | — |
| [`who-data-query`](who-data-query/SKILL.md) | Query public WHO APIs (GHO OData v4, xMart4, Global TB Extranet CSVs, WHDH feeds) for epidemiological and health-system data. | `scripts/who_query.py`, `references/who_apis_catalog.md` |
| [`deep-websearch`](deep-websearch/SKILL.md) | Multi-pass, verify-before-cite web research protocol with query decomposition, triangulation, and source routing. | — |
| [`evidence-distiller`](evidence-distiller/SKILL.md) | Distill pre-selected papers, guidelines, or technical PDFs (1–10 sources) into a citation-anchored Canonical Evidence Brief and fan out into downstream deliverables. | — |

### Documents, Presentations & Media

| Skill | Description | Bundled Assets |
| :--- | :--- | :--- |
| [`my-professional-style`](my-professional-style/SKILL.md) | Minimalist, credibility-first visual and editorial style guide with four registers: Full, Minimal, Ultraminimalist, and Publication. | — |
| [`docx`](docx/SKILL.md) | Create, read, edit, and manipulate Word (`.docx`) documents, including tracked changes, comments, and formatting. | — |
| [`pdf`](pdf/SKILL.md) | Read/extract text and tables, merge, split, rotate, watermark, fill forms, OCR, and generate PDF files. | — |
| [`pptx`](pptx/SKILL.md) | Create, parse, edit, and style PowerPoint (`.pptx`) slide decks and presentations. | — |
| [`xlsx`](xlsx/SKILL.md) | Create, read, edit, clean, format, and chart spreadsheets (`.xlsx`, `.xlsm`, `.csv`, `.tsv`) with zero formula errors. | — |
| [`video-lecture`](video-lecture/SKILL.md) | Narrated instructional video lecture packages and 1080p MP4 explainers via one unified CLI across Deck, Animated Slide MP4, and Cinema MP4 modes with `-16 LUFS` mastering, synced `.srt`/`.md`, caching, and QA gates. | `scripts/lecture_studio.py`, `scripts/audio_pipeline.py`, `scripts/gfx_engine.py`, `scripts/cinema_engine.py`, `references/spec_schema.md`, `references/custom_scenes_example.py` |

### Agent Orchestration, Safety & Meta-Skills

| Skill | Description | Bundled Assets |
| :--- | :--- | :--- |
| [`engine`](engine/SKILL.md) | Route work across execution engines — Claude, Antigravity (Gemini), GLM-5.2 (Z.ai), DeepSeek, and Hermes Agent. | — |
| [`decision-gate`](decision-gate/SKILL.md) | Batch-screen, classify, or triage >10 items (papers, emails, PDFs, images, CSV/JSON rows) using `gemini-decision-2` calibrated probabilities (0 output tokens) and 3-way routing. | `scripts/decide.py`, `references/rubrics/emails.json`, `references/rubrics/literature.json`, `references/rubrics/pdf_triage.json` |
| [`preflight`](preflight/SKILL.md) | Four-gate pre-execution check (**Safe / Clear / Workable / High Value**) for high-stakes or hard-to-reverse actions. | — |
| [`stress-test`](stress-test/SKILL.md) | Adversarial post-execution quality verification for completed drafts, analyses, code, or agent outputs across six targeted attack profiles. | — |
| [`loop-engineering`](loop-engineering/SKILL.md) | Self-applied heuristics for long agent runs (10+ tool calls): exit contracts, stall detection, and structured failure recovery. | — |
| [`graph-mapping`](graph-mapping/SKILL.md) | Decompose complex multi-step, branching, or parallel workflows into explicit directed graphs (DAGs) with typed nodes, routing predicates, and verified edge contracts. | — |
| [`handoff`](handoff/SKILL.md) | Produce a concise, cold-start-ready session handoff brief (writes a dated Markdown report to the workspace or fallback handoffs folder by default unless chat-only is requested). | — |
| [`skill-creator`](skill-creator/SKILL.md) | Author, evaluate, benchmark, and optimize skills and their triggering descriptions. | — |
| [`consolidate-memory`](consolidate-memory/SKILL.md) | Reflective pass over agent memory files to merge duplicates, fix stale facts, and prune the index. | — |
| [`setup-cowork`](setup-cowork/SKILL.md) | Guided Cowork onboarding workflow (role, plugins, connectors, first skill). | — |

### Automation, Web & Productivity

| Skill | Description | Bundled Assets |
| :--- | :--- | :--- |
| [`review-emails`](review-emails/SKILL.md) | Pull Outlook emails and calendar meetings via COM, triage them, and generate daily, weekly, or custom sitreps (HTML + JSON). | `scripts/Get-EmailDigest.ps1` |
| [`schedule`](schedule/SKILL.md) | Create or update recurring or one-shot automated scheduled tasks. | — |
| [`python-web-scraping`](python-web-scraping/SKILL.md) | Pre-flight gates (`robots.txt`, polite fetch discipline) and static-HTML vs. JSON-API vs. JS-rendering routing rules. | — |
| [`tiktok-analytics`](tiktok-analytics/SKILL.md) | Five-stage public TikTok account audit pipeline (Extract → Analyze → Benchmark → Report → Verify). | `references/extraction.md`, `references/analysis.md` |
| [`folder-about`](folder-about/SKILL.md) | Generate a self-contained, quantitative `About.txt` overview documenting any directory. | — |

### Learning & Developer Tools

| Skill | Description | Bundled Assets |
| :--- | :--- | :--- |
| [`lean-certify`](lean-certify/SKILL.md) | Proof-carrying Lean 4 certification gate contract for R/Python analysis outputs: dependency-free state-machine mirror, universal invariants, adversarial bug injection, crash-safe exit codes, QA-report template (references `pc_prep`/`pc_tte`). | — |
| [`mylearning`](mylearning/SKILL.md) | Capture learned concepts as bite-sized, interactive, single-file HTML reference pages and register them on a local library index. | — |
| [`learn`](learn/SKILL.md) | Socratic tutoring and conceptual explanation mode focused on building durable mental models. | — |
| [`mcp-builder`](mcp-builder/SKILL.md) | Guide for designing and building Model Context Protocol (MCP) servers in Python (FastMCP) or Node/TypeScript. | — |

---

## Setup & Sync

### Claude Code

Clone this repository directly into your Claude Code skills directory:

```bash
git clone https://github.com/antoniofl0res/ai-skills.git ~/.claude/skills
```

Skills load automatically at session start and can be invoked by name (e.g., `/preflight`, `/engine`, `/who-data-query`).

### Sharing with Antigravity (Windows)

To keep a single source of truth across both Claude Code and Antigravity, link `~/.gemini/config/skills` to `~/.claude/skills` using a directory junction:

```powershell
New-Item -ItemType Junction -Path "$env:USERPROFILE\.gemini\config\skills" -Target "$env:USERPROFILE\.claude\skills"
```

### Updating

```bash
git -C ~/.claude/skills pull origin master
```

---

## Authoring Conventions

- **One folder per skill**, containing a `SKILL.md` with YAML frontmatter (`name` and `description`).
- **Progressive disclosure**: keep `SKILL.md` concise and move bulky catalogs, schemas, or helper CLIs into `references/` and `scripts/`.
- **Line endings**: normalized to `LF` via `.gitattributes`.
- **Keep scratch files out of Git**: evaluation workspaces (`*-workspace/`), `evals/`, and `__pycache__/` should remain untracked.

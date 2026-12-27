---
name: scientific-literature
description: >-
  Orchestrates multi-database scientific, grey-literature, and clinical trial search across 14
  public APIs via scripts/lit_search.py and scientific-databases MCP: PubMed/PMC, Europe PMC,
  Crossref, OpenAlex, Semantic Scholar, bioRxiv/medRxiv, SciELO Preprints, WHO IRIS, arXiv, DOAJ,
  HAL, Zenodo, ClinicalTrials.gov v2, and ISRCTN. Use whenever the user wants to find papers,
  search research, look up a DOI, PMID, or NCT trial ID, check citations, map a research topic,
  get an author profile, find WHO guidelines/grey literature, search trial registries, retrieve OA
  full text, or surface recent preprints — even casually ("find me some papers on X", "who cites
  this paper?", "any ongoing trials for Y?", "any WHO guidelines on Z?"). Do NOT wait for
  "systematic review" or a database name.
---

# Scientific Literature Search

Query 14 open scientific literature, grey-literature, and clinical trial registry sources via the bundled zero-dependency Python CLI (`scripts/lit_search.py`), complemented by the local `scientific-databases` MCP server:

- **Biomedical & multidisciplinary literature:** PubMed / PMC, Europe PMC, Crossref, OpenAlex (with retraction flagging), Semantic Scholar, DOAJ, HAL Open Archive
- **Preprints:** bioRxiv / medRxiv, SciELO Preprints (Latin American / Ibero-American), arXiv (biostatistics, causal ML, quantitative biology)
- **Grey literature & repositories:** WHO IRIS (WHO guidelines, technical reports, policy briefs), Zenodo (protocols, datasets, software, reports)
- **Clinical trial registries:** ClinicalTrials.gov (API v2), ISRCTN Registry

Route queries intelligently, parallelize across databases, deduplicate literature by DOI and title+year (and trials by NCT/ISRCTN/secondary IDs), and return clean, citation-ready results.

---

## Execution & Hybrid Routing

- **Primary unified CLI (`scripts/lit_search.py`):** Run directly with `python scripts/lit_search.py <subcommand> ...` (zero external dependencies; outputs structured JSON to stdout and sets required `User-Agent` headers). Prefer `scripts/lit_search.py` for parallel multi-database sweeps (`multi`, `trials`), reproducible JSON exports, automatic deduplication, and the 7 sources not exposed by MCP (WHO IRIS, arXiv, DOAJ, HAL, Zenodo, ClinicalTrials.gov, ISRCTN).
- **Local `scientific-databases` MCP server (optional for interactive lookups):** Covers the 7 core sources (PubMed, Europe PMC, Crossref, OpenAlex, Semantic Scholar, bioRxiv/medRxiv, SciELO Preprints) plus 3 niche endpoints not in `lit_search.py`: `get_pubmed_copyright_status`, `search_preprints_by_funder` (by ROR ID), and `get_preprint_categories`.

---

## Available CLI commands (`scripts/lit_search.py`)

### Literature, preprints, and grey literature

| Command | Database | Best for |
|---|---|---|
| `multi "<query>" --sources pubmed,europe-pmc,openalex` | Parallel multi-DB | Default topic search with automatic DOI/title+year deduplication (supports `pubmed`, `europe-pmc`, `openalex`, `crossref`, `semantic-scholar`, `medrxiv`, `biorxiv`, `scielo`, `who-iris`, `arxiv`, `doaj`, `hal`, `zenodo`) |
| `pubmed "<query>" [--sort pub_date] [--date-from YYYY/MM/DD] [--abstracts]` | PubMed (E-utilities) | Primary biomedical search with Boolean, MeSH, date-range, and Publication Type filters |
| `pubmed-meta <pmid...>` | PubMed | Rich XML metadata by PMID: abstract, MeSH terms, grants, PMCID, DOI |
| `pubmed-fulltext <pmcid>` | PubMed Central | Full text from PMC XML when a PMCID is available |
| `pubmed-related <pmid>` | PubMed | "More like this" neighbor discovery from a seed PMID |
| `convert-ids <id...>` | NCBI ID Converter | Convert between PMID, PMCID, and DOI |
| `europe-pmc "<query>" [--oa-only] [--sort cited\|pub_date]` | Europe PMC | Broad biomedical search with structured field queries and OA filtering |
| `europe-pmc-fulltext <pmcid>` | Europe PMC | Full-text XML parsed to clean sections for OA articles |
| `crossref "<query>" [--filter ...] [--sort ...]` | Crossref | DOI lookup, citation counts, publisher/funder metadata, OA links |
| `doi <doi>` | Crossref / bioRxiv | Full record for a known DOI (auto-routes `10.1101/` to bioRxiv/medRxiv) |
| `openalex "<query>" [--filter ...] [--sort cited\|pub_date]` | OpenAlex | 250M+ works, concept/topic mapping, language/OA filters, retraction flag (`is_retracted`), reconstructed abstracts |
| `openalex-author "<name>"` | OpenAlex | Author profile: affiliations, works count, citations, h-index, top topics |
| `semantic-scholar "<query>"` | Semantic Scholar | TL;DR summaries, influential-citation counts, open PDF links |
| `citations <doi_or_s2_id>` | Semantic Scholar / OpenAlex | Forward citations ("who cited this paper?"); auto-falls back to OpenAlex if rate-limited |
| `preprints [--server medrxiv\|biorxiv] [--recent-days 30] [--category ...] [--keywords "..."]` | bioRxiv / medRxiv | Browse preprints by date window/category with optional client-side keyword filter |
| `preprint-doi <doi>` | bioRxiv / medRxiv | Full metadata and PDF URL for a specific preprint DOI |
| `preprints-published [--server medrxiv\|biorxiv] [--recent-days 30]` | bioRxiv / medRxiv | Preprints subsequently published in peer-reviewed journals |
| `scielo-preprints [--keywords "..."] [--recent-days 60]` | SciELO Preprints | Latin American / Ibero-American preprints (pt/es/en) via OAI-PMH with cross-language, accent-insensitive AND filtering |
| `who-iris "<query>" [--language en\|fr\|es\|pt] [--sort pub_date]` | WHO IRIS | WHO clinical guidelines, technical reports, policy briefs, WHA documents |
| `who-iris-item <uuid>` | WHO IRIS | Full item record plus direct PDF bitstream download URLs (resolves DSpace 7 `ORIGINAL` bundle) |
| `arxiv "<query>" [--category stat.ME\|cs.LG\|q-bio] [--sort pub_date]` | arXiv | Biostatistics, causal ML, epidemiology methods, quantitative biology preprints |
| `doaj "<query>" [--sort pub_date]` | DOAJ | Peer-reviewed open-access journals outside MEDLINE, strong LMIC / global-south coverage |
| `hal "<query>" [--language fr\|en] [--sort pub_date]` | HAL Open Archive | Francophone and global-health institutional archive (INSERM, IRD, ANRS, Pasteur) |
| `zenodo "<query>" [--type publication\|dataset\|software] [--sort pub_date]` | Zenodo | Study protocols, datasets, statistical code, reports, grey-literature DOIs |

### Clinical trial registries

| Command | Registry | Best for |
|---|---|---|
| `trials "<query>" [--sources clinicaltrials,isrctn] [--condition ...] [--status ...]` | Parallel trial search | Cross-registry trial search with automatic NCT/ISRCTN/secondary-ID and title deduplication |
| `clinicaltrials ["<query>"] [--condition ...] [--intervention ...] [--status RECRUITING\|COMPLETED]` | ClinicalTrials.gov v2 | Trial status, phase, enrollment, sponsor, countries, and `has_results` flag |
| `trial-id <nct_id>` | ClinicalTrials.gov v2 | Full protocol record including primary and secondary outcome measures |
| `isrctn "<query>"` | ISRCTN Registry | UK, European, and LMIC/global-health clinical trials not registered on ClinicalTrials.gov |

### Batch screening (`scripts/lit_screen.py`)

When a search or systematic/scoping review returns **>10 deduplicated papers**, screen them in parallel with `scripts/lit_screen.py` (zero-dependency REST client for **`gemini-decision-2`**, 0 output tokens, `GEMINI_API_KEY`):

```bash
# Quick screening with auto-generated PICO + study_design + relevance (0–3) rubric
python scripts/lit_screen.py -i results.json \
  --topic "post-discharge mortality in advanced HIV disease" \
  --criterion "is_ahd=Does this study include people with advanced HIV disease (CD4 <200 or WHO stage 3/4)?" \
  --criterion "is_ssa=Is this study conducted in sub-Saharan Africa?" \
  --out-csv screened.csv --out-json screened.json --summary

# Or pass a custom Decisions API questions JSON file
python scripts/lit_screen.py -i results.json --questions rubric.json --out-csv screened.csv --summary
```

- Routes every paper into **`AUTO-INCLUDE`**, **`HUMAN-REVIEW`**, or **`AUTO-EXCLUDE`** using configurable probability/confidence/score thresholds (`--include-prob`, `--exclude-prob`, `--min-confidence`, `--include-score`, `--exclude-score`).
- Transport, retries, and routing delegate to the shared **`decision-gate`** CLI (`C:\Users\Antonio Flores\.claude\skills\decision-gate\scripts\decide.py`). For Stage 2 full-text PDF eligibility screening, run `decide.py files <pdf_dir> --resolution medium --questions stage2_rubric.json`.
- **2-stage abstract enrichment:** If `summary.human_review_missing_abstract > 0`, fetch missing abstracts via `lit_search.py pubmed-meta` / `doi` **only** for those `HUMAN-REVIEW` items and re-screen.

**When to prefer PubMed over Europe PMC:**

- User supplies a PMID directly.
- Query benefits from native MeSH controlled vocabulary or Publication Type filters (e.g. `Clinical Trial[pt]`, `Systematic Review[pt]`).
- You need grant/funding data, MeSH term lists, or "More like this" discovery from seed PMIDs.
- Date-sensitive retrieval where `YYYY/MM/DD` precision matters.

**Rate-limit and API caveats:**

- **Semantic Scholar:** The unauthenticated public endpoint can return HTTP 429 under load. Rely on OpenAlex, Crossref, and Europe PMC if throttled; `citations` falls back to OpenAlex automatically for DOIs.
- **arXiv:** Terms request at most 1 call every 3 seconds; avoid rapid back-to-back calls.
- **bioRxiv / medRxiv:** Upstream API filters by date range and category only; `--keywords` filters client-side across the fetched window (default 30 days, up to 3 pages). Use `--server medrxiv` for clinical, epidemiological, and public health topics.
- **SciELO Preprints:** Harvests a date window via OAI-PMH (default 60 days) and filters `--keywords` client-side across all language versions (accent-insensitive AND). Widen `--recent-days` if too few hits return.

---

## Routing guide

### Keyword / topic search

- Start with `multi "<query>" --sources pubmed,europe-pmc,openalex --limit 10`.
- Add `doaj` when LMIC / non-MEDLINE open-access journals matter.
- Add `who-iris` for global health guidelines, technical reports, or policy context.
- Add `arxiv` for biostatistics, causal inference, or ML methodology.
- Add `hal` for Francophone or IRD/INSERM/ANRS/MSF-adjacent global-health literature.
- Add `zenodo` for protocols, datasets, software, or grey literature.
- Add `semantic-scholar` when TL;DR summaries or AI/ML-adjacent coverage help; add `crossref` for funder metadata.
- Add `medrxiv` (or `biorxiv`) for fast-moving topics where peer review lags the research front. Flag all preprints clearly as **[PREPRINT - not peer reviewed]**.

### Clinical trials & ongoing studies

- Run `trials "<query>" --sources clinicaltrials,isrctn --limit 15` (with `--condition` or `--status` when relevant).
- For a known NCT identifier, run `trial-id <nct_id>` to retrieve primary/secondary outcomes.
- Keep trial registry records in a distinct section from peer-reviewed journal articles, noting status, phase, enrollment, and whether results are posted.

### WHO guidelines & grey literature

- Run `who-iris "<query>" --sort pub_date` (add `--language fr|es|pt` if needed).
- When a direct PDF link is needed, follow up with `who-iris-item <uuid>`.
- Pair with `zenodo "<query>" --type publication` for NGO/consortium technical reports and protocols.

### User supplies a PMID, DOI, or NCT ID

- **PMID:** `pubmed-meta <pmid>`; if full text is requested and a PMCID exists (or via `convert-ids <pmid>`), run `pubmed-fulltext <pmcid>`.
- **DOI:** `doi <doi>` (auto-routes `10.1101/` to bioRxiv/medRxiv, otherwise Crossref); optionally follow with `citations <doi>`.
- **NCT ID:** `trial-id <nct_id>`.

### User asks "who cites this?" or wants an author profile

- Forward citations: `citations <doi>` (Semantic Scholar with automatic OpenAlex fallback).
- Author profile: `openalex-author "<name>"`.

### Latin American / Ibero-American & Francophone evidence

- **Latin American (es/pt):** Run `openalex` (`--filter language:pt` or `--filter language:es`), `doaj`, and `crossref` with native-language terms (e.g. `dengue AND (embarazo OR gravidez OR gestacao)`), plus `scielo-preprints --keywords "<terms>"`.
- **Francophone (fr):** Add `hal "<query>" --language fr` and `openalex --filter language:fr` (plus `who-iris --language fr` for WHO French editions).

### Systematic or scoping review

- Literature pass: `multi "<query>" --sources pubmed,europe-pmc,openalex,doaj,medrxiv,scielo --limit 20` (add `arxiv`, `who-iris`, `hal`, or `zenodo` when in scope).
- Trial registry pass: `trials "<query>" --sources clinicaltrials,isrctn --limit 20`.
- Regional pass: run native-language `openalex` / `doaj` / `crossref` queries when relevant.
- Always surface the **Manual-search caveats** below when reporting PRISMA 2020 search coverage.

---

## Manual-search caveats (non-API or restricted sources)

State plainly in systematic/scoping review outputs which recommended databases could not be queried programmatically:

- **LILACS / VHL (BIREME/PAHO):** No public search API; must be searched manually at [pesquisa.bvsalud.org](https://pesquisa.bvsalud.org) (export RIS/CSV).
- **SciELO Journals (peer-reviewed):** `search.scielo.org` blocks automated search (HTTP 403); `openalex` (language-filtered) and `doaj` serve as programmatic proxies alongside `scielo-preprints`.
- **WHO ICTRP:** Programmatic web service is restricted to institutional partners; `trials` covers ClinicalTrials.gov and ISRCTN, while full multi-registry ICTRP checks require the WHO portal.
- **Commercial / subscription databases:** Embase, Scopus, Web of Science, Cochrane CENTRAL, CINAHL, and PsycINFO require institutional subscriptions/keys (note that Cochrane Reviews are indexed in PubMed and Europe PMC).

---

## Publisher verification safeguards

When using Academic Research Connectors or another browser-based publisher verifier, verify only a small selected set and preserve the discovery packet; do not repeat discovery during verification.

### Validate verification statuses

Treat the connector status as a raw signal, not final proof. Before accepting `article_detail_verified`, require both:

- A valid article page: no CAPTCHA, robot/automated-traffic challenge, security check, service-unavailable message, or other error page.
- An article-identity match: normalized title or DOI matches the expected record. Do not substitute a similar article.

Store both `raw_connector_status` and `effective_status`. Assign the effective status as follows:

- `article_detail_verified`: valid article page and title/DOI match.
- `source_blocked`: CAPTCHA, robot, security, or automated-traffic challenge.
- `source_unavailable`: service-unavailable or other non-article error page.
- `metadata_mismatch`: valid page, but neither title nor DOI matches.
- `url_not_allowed`: publisher host is unsupported; do not force verification.

Keep `search_result_page` distinct from detail verification. A visible PDF or OA label is not proof of full-text entitlement or assessment. Report conflicting publisher and API metadata without silently overwriting either source.

### Stop further detail requests for a blocked publisher

On the first CAPTCHA, robot, security, or automated-traffic challenge from a publisher host:

1. Mark the current record `source_blocked` and stop further detail-page requests to that host for the current run.
2. Mark its remaining selected records `not_attempted_source_blocked`; preserve their existing search-result or API evidence.
3. Continue verification on other publisher hosts where appropriate.
4. Do not retry, bypass, or route around the challenge.

In the verification summary, report attempted, verified, blocked, unavailable, mismatched, and not-attempted counts separately. Preserve raw connector statuses for audit, but base claims and coverage totals on effective statuses.

---

## Output format

Return results as a numbered reference list. For each paper:

```
[N] Authors (Year). Title. *Journal* [or *Preprint: medRxiv/bioRxiv/arXiv/SciELO Preprints* or *WHO IRIS / Zenodo*]. DOI/URL.
    -> [1-2 sentence note: relevance, citation count, OA status, TL;DR, or preprint/grey-lit status]
```

- **Deduplicate** across databases (match on DOI first, then normalized title+year; trials by NCT/ISRCTN/secondary ID).
- Flag open-access papers with **[OA]**, preprints with **[PREPRINT - not peer reviewed]**, grey literature with **[GREY LIT]**, and any retracted work (`is_retracted: true`) prominently with **[RETRACTED]**.
- List clinical trial registry hits in a separate sub-section with NCT/ISRCTN ID, status, phase, enrollment, and results flag.
- End with a one-line summary: deduplicated counts, databases/registries queried, and any notable gaps (throttling or manual-search caveats).

---

## Practical tips

- **PubMed Boolean & field tags:** Use `AND`, `OR`, `NOT`, field tags (`[Title]`, `[MeSH Terms]`, `[Author]`, `[Journal]`), and Publication Type filters (`Clinical Trial[pt]`, `Systematic Review[pt]`, `Meta-Analysis[pt]`). Prefer MeSH terms for clinical precision.
- **Date formats:** PubMed uses `YYYY/MM/DD`; bioRxiv/medRxiv use `YYYY-MM-DD`; OpenAlex uses `publication_year:YYYY-YYYY` inside `--filter`.
- **OpenAlex combined filter:** `--filter publication_year:2020-2026,open_access.is_oa:true` is a high-signal filter for recent open-access literature.
- **Europe PMC field tags:** `AUTH:surname`, `JOURNAL:"lancet"`, `DISEASE:"histoplasmosis"`.
- **Zero-results recovery:** If a search returns zero hits, widen the query (drop restrictive field tags, add synonyms) and retry once.
- **Semantic Scholar TL;DR:** Machine-generated—useful for rapid triage, not a substitute for reading the abstract/full text.

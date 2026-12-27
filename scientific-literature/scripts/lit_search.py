#!/usr/bin/env python3
"""
Multi-database scientific literature and clinical trial search CLI.

Queries 14 free public APIs with zero external dependencies (Python 3 stdlib only):
Literature & grey literature:
- PubMed / PMC (NCBI E-utilities & ID Converter)
- Europe PMC REST API
- Crossref REST API
- OpenAlex REST API (with retraction flag)
- Semantic Scholar Graph API (with OpenAlex citation fallback)
- bioRxiv / medRxiv REST API
- SciELO Preprints (OAI-PMH with cross-language, accent-insensitive keyword filtering)
- WHO IRIS (DSpace 7 REST API — WHO guidelines, technical reports, policy briefs)
- arXiv (Atom 1.0 XML API — biostatistics, causal ML, quantitative biology)
- DOAJ (Search API v4 — global open-access journals)
- HAL Open Archive (Solr JSON API — Francophone & global-health research)
- Zenodo (REST API — protocols, datasets, software, grey literature)

Clinical trial registries:
- ClinicalTrials.gov (REST API v2)
- ISRCTN Registry (XML API)
"""

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = (
    "Mozilla/5.0 (compatible; Google-Agent; "
    "+https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
)
DEFAULT_TIMEOUT = 20


def http_get(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> bytes:
    if params:
        clean = {k: v for k, v in params.items() if v is not None and v != ""}
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{urllib.parse.urlencode(clean, doseq=True)}"
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json, application/xml, text/xml, */*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def http_get_json(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> Any:
    raw = http_get(url, params=params, headers=headers, timeout=timeout)
    return json.loads(raw.decode("utf-8", errors="replace"))


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def norm_doi(doi: Optional[str]) -> str:
    if not doi:
        return ""
    d = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/", "doi:"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    return d.strip()


def norm_title(title: Optional[str]) -> str:
    if not title:
        return ""
    t = strip_accents(title.lower())
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def extract_year(date_str: Optional[str]) -> Optional[int]:
    if not date_str:
        return None
    m = re.search(r"\b(19|20)\d{2}\b", str(date_str))
    return int(m.group(0)) if m else None


def reconstruct_openalex_abstract(inv_index: Optional[Dict[str, List[int]]]) -> str:
    if not inv_index or not isinstance(inv_index, dict):
        return ""
    words: List[Tuple[int, str]] = []
    for word, positions in inv_index.items():
        for pos in positions:
            words.append((pos, word))
    words.sort(key=lambda x: x[0])
    return " ".join(w for _, w in words)


def clean_html(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


# ---------------------------------------------------------------------------
# PubMed / PMC (NCBI E-utilities)
# ---------------------------------------------------------------------------

def search_pubmed(
    query: str,
    limit: int = 10,
    sort: str = "relevance",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    include_abstracts: bool = False,
) -> Dict[str, Any]:
    esearch_params: Dict[str, Any] = {
        "db": "pubmed",
        "term": query,
        "retmax": limit,
        "retmode": "json",
        "sort": "pub_date" if sort in ("pub_date", "date", "most_recent") else "relevance",
    }
    if date_from or date_to:
        esearch_params["datetype"] = "pdat"
        esearch_params["mindate"] = date_from or "1900/01/01"
        esearch_params["maxdate"] = date_to or dt.date.today().strftime("%Y/%m/%d")

    search_data = http_get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
        params=esearch_params,
    )
    esearch = search_data.get("esearchresult", {})
    pmids = esearch.get("idlist", [])
    total = int(esearch.get("count", 0))
    if not pmids:
        return {"source": "pubmed", "total": total, "results": []}

    if include_abstracts:
        records = fetch_pubmed_xml_records(pmids)
        return {"source": "pubmed", "total": total, "results": records}

    summary_data = http_get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
        params={"db": "pubmed", "id": ",".join(pmids), "retmode": "json"},
    )
    result_map = summary_data.get("result", {})
    records = []
    for pmid in pmids:
        item = result_map.get(pmid)
        if not item:
            continue
        doi = ""
        pmcid = ""
        for aid in item.get("articleids", []):
            if aid.get("idtype") == "doi":
                doi = norm_doi(aid.get("value"))
            elif aid.get("idtype") == "pmc":
                pmcid = aid.get("value", "")
        authors = [a.get("name", "") for a in item.get("authors", []) if a.get("name")]
        pubdate = item.get("pubdate", "")
        records.append({
            "source": "pubmed",
            "pmid": pmid,
            "pmcid": pmcid or None,
            "doi": doi or None,
            "title": (item.get("title") or "").rstrip("."),
            "authors": authors,
            "journal": item.get("fulljournalname") or item.get("source") or "",
            "year": extract_year(pubdate),
            "pub_date": pubdate,
            "pub_types": item.get("pubtype", []),
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "is_oa": bool(pmcid),
            "is_preprint": False,
        })
    return {"source": "pubmed", "total": total, "results": records}


def fetch_pubmed_xml_records(pmids: List[str]) -> List[Dict[str, Any]]:
    raw = http_get(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
        params={"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"},
    )
    root = ET.fromstring(raw)
    records = []
    for article in root.findall(".//PubmedArticle"):
        pmid = (article.findtext(".//MedlineCitation/PMID") or "").strip()
        title_el = article.find(".//Article/ArticleTitle")
        title = "".join(title_el.itertext()).strip().rstrip(".") if title_el is not None else ""
        journal = (article.findtext(".//Article/Journal/Title") or "").strip()
        year_text = (
            article.findtext(".//Article/Journal/JournalIssue/PubDate/Year")
            or article.findtext(".//Article/Journal/JournalIssue/PubDate/MedlineDate")
            or ""
        )

        authors = []
        for au in article.findall(".//Article/AuthorList/Author"):
            last = au.findtext("LastName") or ""
            fore = au.findtext("ForeName") or au.findtext("Initials") or ""
            coll = au.findtext("CollectiveName") or ""
            if last:
                authors.append(f"{last} {fore}".strip())
            elif coll:
                authors.append(coll.strip())

        abstract_parts = []
        for ab in article.findall(".//Article/Abstract/AbstractText"):
            label = ab.attrib.get("Label")
            text = "".join(ab.itertext()).strip()
            if text:
                abstract_parts.append(f"{label}: {text}" if label else text)
        abstract = " ".join(abstract_parts)

        mesh_terms = [
            (m.text or "").strip()
            for m in article.findall(".//MeshHeadingList/MeshHeading/DescriptorName")
            if m.text
        ]
        pub_types = [
            (pt.text or "").strip()
            for pt in article.findall(".//PublicationTypeList/PublicationType")
            if pt.text
        ]
        grants = []
        for g in article.findall(".//GrantList/Grant"):
            gid = (g.findtext("GrantID") or "").strip()
            agency = (g.findtext("Agency") or "").strip()
            if gid or agency:
                grants.append(f"{agency} ({gid})" if gid and agency else (agency or gid))

        doi = ""
        pmcid = ""
        for aid in article.findall(".//PubmedData/ArticleIdList/ArticleId"):
            id_type = aid.attrib.get("IdType")
            val = (aid.text or "").strip()
            if id_type == "doi":
                doi = norm_doi(val)
            elif id_type == "pmc":
                pmcid = val

        records.append({
            "source": "pubmed",
            "pmid": pmid,
            "pmcid": pmcid or None,
            "doi": doi or None,
            "title": title,
            "authors": authors,
            "journal": journal,
            "year": extract_year(year_text),
            "abstract": abstract,
            "mesh_terms": mesh_terms,
            "pub_types": pub_types,
            "grants": grants,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "is_oa": bool(pmcid),
            "is_preprint": False,
        })
    return records


def get_pubmed_fulltext(pmcid: str, max_chars: int = 25000) -> Dict[str, Any]:
    cid = pmcid.strip().upper()
    if not cid.startswith("PMC"):
        cid = f"PMC{cid}"
    raw = http_get(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
        params={"db": "pmc", "id": cid, "retmode": "xml"},
        timeout=30,
    )
    root = ET.fromstring(raw)
    title_el = root.find(".//article-title")
    title = "".join(title_el.itertext()).strip() if title_el is not None else ""
    sections = []
    for ab in root.findall(".//abstract"):
        txt = re.sub(r"\s+", " ", "".join(ab.itertext())).strip()
        if txt:
            sections.append({"heading": "Abstract", "text": txt})
    for sec in root.findall(".//body/sec"):
        sec_title_el = sec.find("title")
        heading = "".join(sec_title_el.itertext()).strip() if sec_title_el is not None else "Section"
        body_text = re.sub(r"\s+", " ", "".join(sec.itertext())).strip()
        if heading and body_text.startswith(heading):
            body_text = body_text[len(heading):].strip()
        sections.append({"heading": heading, "text": body_text})
    full_text = "\n\n".join(f"## {s['heading']}\n{s['text']}" for s in sections)
    truncated = len(full_text) > max_chars
    return {
        "source": "pmc",
        "pmcid": cid,
        "title": title,
        "truncated": truncated,
        "text": full_text[:max_chars],
    }


def find_related_pubmed(pmid: str, limit: int = 10) -> Dict[str, Any]:
    data = http_get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi",
        params={
            "dbfrom": "pubmed",
            "db": "pubmed",
            "id": pmid.strip(),
            "cmd": "neighbor_score",
            "retmode": "json",
        },
    )
    related_ids = []
    for ls in data.get("linksets", []):
        for lsd in ls.get("linksetdbs", []):
            if lsd.get("linkname") == "pubmed_pubmed":
                for link in lsd.get("links", []):
                    lid = str(link.get("id") if isinstance(link, dict) else link)
                    if lid != str(pmid).strip():
                        related_ids.append(lid)
    related_ids = related_ids[:limit]
    if not related_ids:
        return {"source": "pubmed_related", "seed_pmid": pmid, "results": []}
    records = fetch_pubmed_xml_records(related_ids)
    return {"source": "pubmed_related", "seed_pmid": pmid, "results": records}


def convert_pubmed_ids(ids: List[str]) -> Dict[str, Any]:
    data = http_get_json(
        "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/",
        params={"format": "json", "ids": ",".join(ids)},
    )
    return {"source": "ncbi_id_converter", "records": data.get("records", [])}


# ---------------------------------------------------------------------------
# Europe PMC
# ---------------------------------------------------------------------------

def search_europe_pmc(
    query: str,
    limit: int = 10,
    sort: Optional[str] = None,
    oa_only: bool = False,
) -> Dict[str, Any]:
    q = f"({query}) AND OPEN_ACCESS:y" if oa_only else query
    params: Dict[str, Any] = {
        "query": q,
        "resultType": "core",
        "pageSize": limit,
        "format": "json",
    }
    if sort == "cited":
        params["sort"] = "CITED desc"
    elif sort in ("date", "pub_date"):
        params["sort"] = "P_PDATE_D desc"

    data = http_get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params=params)
    items = data.get("resultList", {}).get("result", [])
    records = []
    for it in items:
        doi = norm_doi(it.get("doi"))
        pmid = it.get("pmid")
        pmcid = it.get("pmcid")
        is_preprint = (it.get("pubType") or "").lower() == "preprint" or it.get("source") == "PPR"
        authors = []
        for a in (it.get("authorList", {}) or {}).get("author", []):
            name = a.get("fullName") or a.get("collectiveName")
            if name:
                authors.append(name)
        url = (
            f"https://doi.org/{doi}"
            if doi
            else (f"https://europepmc.org/article/{it.get('source', 'MED')}/{it.get('id', '')}")
        )
        records.append({
            "source": "europe_pmc",
            "pmid": pmid,
            "pmcid": pmcid,
            "doi": doi or None,
            "title": (it.get("title") or "").rstrip("."),
            "authors": authors,
            "journal": it.get("journalTitle") or it.get("bookOrReportDetails", {}).get("publisher", "") or "",
            "year": int(it["pubYear"]) if str(it.get("pubYear", "")).isdigit() else None,
            "cited_by_count": it.get("citedByCount"),
            "is_oa": it.get("isOpenAccess") == "Y" or bool(pmcid),
            "is_preprint": is_preprint,
            "abstract": clean_html(it.get("abstractText")),
            "url": url,
        })
    return {"source": "europe_pmc", "total": data.get("hitCount", len(records)), "results": records}


def fetch_europe_pmc_fulltext(pmcid: str, max_chars: int = 25000) -> Dict[str, Any]:
    cid = pmcid.strip().upper()
    if not cid.startswith("PMC"):
        cid = f"PMC{cid}"
    raw = http_get(
        f"https://www.ebi.ac.uk/europepmc/webservices/rest/{cid}/fullTextXML",
        timeout=30,
    )
    root = ET.fromstring(raw)
    title_el = root.find(".//article-title")
    title = "".join(title_el.itertext()).strip() if title_el is not None else ""
    parts = []
    for sec in root.findall(".//body/sec"):
        t_el = sec.find("title")
        heading = "".join(t_el.itertext()).strip() if t_el is not None else "Section"
        body = re.sub(r"\s+", " ", "".join(sec.itertext())).strip()
        if heading and body.startswith(heading):
            body = body[len(heading):].strip()
        parts.append(f"## {heading}\n{body}")
    text = "\n\n".join(parts)
    return {
        "source": "europe_pmc_fulltext",
        "pmcid": cid,
        "title": title,
        "truncated": len(text) > max_chars,
        "text": text[:max_chars],
    }


# ---------------------------------------------------------------------------
# Crossref
# ---------------------------------------------------------------------------

def _parse_crossref_item(it: Dict[str, Any]) -> Dict[str, Any]:
    doi = norm_doi(it.get("DOI"))
    title = (it.get("title") or [""])[0]
    authors = []
    for a in it.get("author", []) or []:
        given = a.get("given", "")
        family = a.get("family", "")
        name = f"{family}, {given}".strip(", ") if family else a.get("name", "")
        if name:
            authors.append(name)
    year = None
    for date_field in ("published-print", "published-online", "issued", "created"):
        parts = (it.get(date_field) or {}).get("date-parts", [[]])
        if parts and parts[0] and parts[0][0]:
            year = int(parts[0][0])
            break
    journal = (it.get("container-title") or [""])[0]
    funders = [f.get("name") for f in (it.get("funder") or []) if f.get("name")]
    is_preprint = it.get("type") == "posted-content"
    oa_links = [
        lk.get("URL")
        for lk in (it.get("link") or [])
        if lk.get("URL") and lk.get("content-type") in ("application/pdf", "unspecified")
    ]
    return {
        "source": "crossref",
        "doi": doi or None,
        "title": title,
        "authors": authors,
        "journal": journal,
        "year": year,
        "cited_by_count": it.get("is-referenced-by-count"),
        "funders": funders,
        "type": it.get("type"),
        "is_preprint": is_preprint,
        "is_oa": bool(oa_links),
        "pdf_urls": oa_links[:3],
        "abstract": clean_html(it.get("abstract")),
        "url": f"https://doi.org/{doi}" if doi else it.get("URL", ""),
    }


def search_crossref(
    query: str,
    limit: int = 10,
    cr_filter: Optional[str] = None,
    sort: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"query": query, "rows": limit}
    if cr_filter:
        params["filter"] = cr_filter
    if sort:
        params["sort"] = sort
        params["order"] = "desc"
    data = http_get_json("https://api.crossref.org/works", params=params)
    msg = data.get("message", {})
    items = msg.get("items", [])
    return {
        "source": "crossref",
        "total": msg.get("total-results", len(items)),
        "results": [_parse_crossref_item(it) for it in items],
    }


def fetch_doi_metadata(doi: str) -> Dict[str, Any]:
    d = norm_doi(doi)
    if d.startswith("10.1101/"):
        pre = get_preprint(d)
        if pre.get("results"):
            return pre
    data = http_get_json(f"https://api.crossref.org/works/{urllib.parse.quote(d, safe='/')}")
    return {"source": "crossref", "record": _parse_crossref_item(data.get("message", {}))}


# ---------------------------------------------------------------------------
# OpenAlex
# ---------------------------------------------------------------------------

def _parse_openalex_work(w: Dict[str, Any]) -> Dict[str, Any]:
    doi = norm_doi(w.get("doi"))
    ids = w.get("ids") or {}
    pmid = ids.get("pmid", "").replace("https://pubmed.ncbi.nlm.nih.gov/", "") or None
    pmcid = ids.get("pmcid", "").replace("https://www.ncbi.nlm.nih.gov/pmc/articles/", "").strip("/") or None
    authors = [
        (a.get("author") or {}).get("display_name", "")
        for a in (w.get("authorships") or [])
        if (a.get("author") or {}).get("display_name")
    ]
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    journal = src.get("display_name") or ""
    oa = w.get("open_access") or {}
    is_preprint = w.get("type") == "preprint" or src.get("type") == "repository"
    return {
        "source": "openalex",
        "openalex_id": w.get("id"),
        "doi": doi or None,
        "pmid": pmid,
        "pmcid": pmcid,
        "title": w.get("display_name") or w.get("title") or "",
        "authors": authors,
        "journal": journal,
        "year": w.get("publication_year"),
        "language": w.get("language"),
        "cited_by_count": w.get("cited_by_count"),
        "is_oa": bool(oa.get("is_oa")),
        "oa_url": oa.get("oa_url"),
        "is_preprint": is_preprint,
        "is_retracted": bool(w.get("is_retracted")),
        "abstract": reconstruct_openalex_abstract(w.get("abstract_inverted_index")),
        "url": f"https://doi.org/{doi}" if doi else (w.get("id") or ""),
    }


def search_openalex(
    query: Optional[str] = None,
    limit: int = 10,
    oa_filter: Optional[str] = None,
    sort: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"per-page": limit}
    if query:
        params["search"] = query
    if oa_filter:
        params["filter"] = oa_filter
    if sort == "cited":
        params["sort"] = "cited_by_count:desc"
    elif sort in ("date", "pub_date"):
        params["sort"] = "publication_date:desc"
    data = http_get_json("https://api.openalex.org/works", params=params)
    results = [_parse_openalex_work(w) for w in data.get("results", [])]
    return {
        "source": "openalex",
        "total": (data.get("meta") or {}).get("count", len(results)),
        "results": results,
    }


def get_openalex_author(query: str, limit: int = 5) -> Dict[str, Any]:
    data = http_get_json("https://api.openalex.org/authors", params={"search": query, "per-page": limit})
    authors = []
    for a in data.get("results", []):
        affs = [
            (af.get("institution") or {}).get("display_name")
            for af in (a.get("affiliations") or [])
            if (af.get("institution") or {}).get("display_name")
        ]
        topics = [t.get("display_name") for t in (a.get("topics") or [])[:5] if t.get("display_name")]
        stats = a.get("summary_stats") or {}
        authors.append({
            "openalex_id": a.get("id"),
            "name": a.get("display_name"),
            "orcid": a.get("orcid"),
            "works_count": a.get("works_count"),
            "cited_by_count": a.get("cited_by_count"),
            "h_index": stats.get("h_index"),
            "i10_index": stats.get("i10_index"),
            "affiliations": affs[:5],
            "top_topics": topics,
        })
    return {"source": "openalex_author", "results": authors}


# ---------------------------------------------------------------------------
# Semantic Scholar (with OpenAlex citation fallback)
# ---------------------------------------------------------------------------

S2_FIELDS = (
    "title,authors,year,venue,citationCount,influentialCitationCount,"
    "isOpenAccess,openAccessPdf,tldr,externalIds,url"
)


def _parse_s2_paper(p: Dict[str, Any]) -> Dict[str, Any]:
    ext = p.get("externalIds") or {}
    doi = norm_doi(ext.get("DOI"))
    tldr = (p.get("tldr") or {}).get("text") if isinstance(p.get("tldr"), dict) else None
    pdf_url = (p.get("openAccessPdf") or {}).get("url") if isinstance(p.get("openAccessPdf"), dict) else None
    return {
        "source": "semantic_scholar",
        "paper_id": p.get("paperId"),
        "doi": doi or None,
        "pmid": ext.get("PubMed"),
        "title": p.get("title") or "",
        "authors": [a.get("name", "") for a in (p.get("authors") or []) if a.get("name")],
        "journal": p.get("venue") or "",
        "year": p.get("year"),
        "cited_by_count": p.get("citationCount"),
        "influential_citations": p.get("influentialCitationCount"),
        "is_oa": bool(p.get("isOpenAccess")),
        "oa_url": pdf_url,
        "tldr": tldr,
        "is_preprint": False,
        "url": f"https://doi.org/{doi}" if doi else (p.get("url") or ""),
    }


def search_semantic_scholar(query: str, limit: int = 10) -> Dict[str, Any]:
    try:
        data = http_get_json(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={"query": query, "limit": limit, "fields": S2_FIELDS},
        )
        items = data.get("data") or []
        return {
            "source": "semantic_scholar",
            "total": data.get("total", len(items)),
            "results": [_parse_s2_paper(p) for p in items],
        }
    except urllib.error.HTTPError as e:
        return {
            "source": "semantic_scholar",
            "error": f"HTTP {e.code} ({e.reason}) - Semantic Scholar public rate limit; rely on OpenAlex/Crossref/Europe PMC.",
            "results": [],
        }


def get_paper_citations(identifier: str, limit: int = 20) -> Dict[str, Any]:
    ident = identifier.strip()
    doi = norm_doi(ident) if "10." in ident else ""
    s2_id = f"DOI:{doi}" if doi else ident
    try:
        cite_fields = "title,authors,year,venue,citationCount,influentialCitationCount,isOpenAccess,openAccessPdf,externalIds,url"
        data = http_get_json(
            f"https://api.semanticscholar.org/graph/v1/paper/{urllib.parse.quote(s2_id, safe=':/')}/citations",
            params={"limit": limit, "fields": cite_fields},
        )
        citing = [_parse_s2_paper(it.get("citingPaper", {})) for it in (data.get("data") or []) if it.get("citingPaper")]
        return {"source": "semantic_scholar_citations", "target": s2_id, "results": citing}
    except Exception as e:
        if doi:
            try:
                w = http_get_json(f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}")
                oa_id = (w.get("id") or "").split("/")[-1]
                if oa_id:
                    cites = search_openalex(oa_filter=f"cites:{oa_id}", limit=limit, sort="cited")
                    cites["fallback_note"] = f"Semantic Scholar unavailable ({e}); used OpenAlex forward citations."
                    cites["target"] = doi
                    return cites
            except Exception:
                pass
        return {"source": "citations", "target": ident, "error": str(e), "results": []}


# ---------------------------------------------------------------------------
# bioRxiv / medRxiv
# ---------------------------------------------------------------------------

def _parse_biorxiv_item(it: Dict[str, Any], server: str) -> Dict[str, Any]:
    doi = norm_doi(it.get("doi"))
    authors = [a.strip() for a in (it.get("authors") or "").split(";") if a.strip()]
    date_str = it.get("date") or ""
    version = it.get("version") or "1"
    published = it.get("published")
    published_doi = norm_doi(published) if published and published != "NA" else None
    return {
        "source": server,
        "doi": doi or None,
        "title": it.get("title") or "",
        "authors": authors,
        "journal": f"Preprint: {server}",
        "category": it.get("category"),
        "year": extract_year(date_str),
        "pub_date": date_str,
        "is_oa": True,
        "is_preprint": True,
        "published_doi": published_doi,
        "abstract": it.get("abstract") or "",
        "pdf_url": f"https://www.{server}.org/content/{doi}v{version}.full.pdf" if doi else None,
        "url": f"https://doi.org/{doi}" if doi else "",
    }


def search_preprints(
    server: str = "medrxiv",
    recent_days: int = 30,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    category: Optional[str] = None,
    keywords: Optional[str] = None,
    limit: int = 20,
    max_pages: int = 3,
) -> Dict[str, Any]:
    srv = "biorxiv" if server.lower() == "biorxiv" else "medrxiv"
    end_d = date_to or dt.date.today().strftime("%Y-%m-%d")
    start_d = date_from or (dt.date.today() - dt.timedelta(days=recent_days)).strftime("%Y-%m-%d")
    kw_tokens = [strip_accents(k.lower()) for k in (keywords or "").split() if k.strip()]

    matched: List[Dict[str, Any]] = []
    cursor = 0
    total_scanned = 0
    for _ in range(max_pages):
        url = f"https://api.biorxiv.org/details/{srv}/{start_d}/{end_d}/{cursor}"
        params = {"category": category.replace(" ", "_")} if category else None
        data = http_get_json(url, params=params, timeout=25)
        coll = data.get("collection") or []
        if not coll:
            break
        total_scanned += len(coll)
        for it in coll:
            if category and category.lower() not in (it.get("category") or "").lower():
                continue
            if kw_tokens:
                hay = strip_accents(f"{it.get('title', '')} {it.get('abstract', '')} {it.get('category', '')}".lower())
                if not all(tok in hay for tok in kw_tokens):
                    continue
            matched.append(_parse_biorxiv_item(it, srv))
            if len(matched) >= limit:
                break
        if len(matched) >= limit or len(coll) < 100:
            break
        cursor += 100

    return {
        "source": srv,
        "window": f"{start_d} to {end_d}",
        "scanned": total_scanned,
        "results": matched[:limit],
    }


def get_preprint(doi: str, server: Optional[str] = None) -> Dict[str, Any]:
    d = norm_doi(doi)
    servers = [server] if server else ["medrxiv", "biorxiv"]
    for srv in servers:
        data = http_get_json(f"https://api.biorxiv.org/details/{srv}/{d}")
        coll = data.get("collection") or []
        if coll:
            latest = coll[-1]
            return {"source": srv, "results": [_parse_biorxiv_item(latest, srv)]}
    return {"source": server or "biorxiv/medrxiv", "results": []}


def search_published_preprints(
    server: str = "medrxiv",
    recent_days: int = 30,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    srv = "biorxiv" if server.lower() == "biorxiv" else "medrxiv"
    end_d = date_to or dt.date.today().strftime("%Y-%m-%d")
    start_d = date_from or (dt.date.today() - dt.timedelta(days=recent_days)).strftime("%Y-%m-%d")
    data = http_get_json(f"https://api.biorxiv.org/pubs/{srv}/{start_d}/{end_d}/0", timeout=25)
    coll = (data.get("collection") or [])[:limit]
    results = []
    for it in coll:
        results.append({
            "source": f"{srv}_published",
            "preprint_doi": norm_doi(it.get("biorxiv_doi")),
            "published_doi": norm_doi(it.get("published_doi")),
            "journal": it.get("published_journal"),
            "title": it.get("preprint_title"),
            "authors": it.get("preprint_authors"),
            "preprint_date": it.get("preprint_date"),
            "published_date": it.get("published_date"),
            "category": it.get("preprint_category"),
        })
    return {"source": f"{srv}_published", "window": f"{start_d} to {end_d}", "results": results}


# ---------------------------------------------------------------------------
# SciELO Preprints (OAI-PMH)
# ---------------------------------------------------------------------------

def search_scielo_preprints(
    keywords: Optional[str] = None,
    recent_days: int = 60,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 20,
    max_pages: int = 3,
) -> Dict[str, Any]:
    start_d = date_from or (dt.date.today() - dt.timedelta(days=recent_days)).strftime("%Y-%m-%d")
    end_d = date_to or dt.date.today().strftime("%Y-%m-%d")
    kw_tokens = [strip_accents(k.lower()) for k in (keywords or "").split() if k.strip()]

    ns = {
        "oai": "http://www.openarchives.org/OAI/2.0/",
        "dc": "http://purl.org/dc/elements/1.1/",
    }
    base_url = "https://preprints.scielo.org/index.php/scielo/oai"
    token: Optional[str] = None
    results: List[Dict[str, Any]] = []
    scanned = 0

    for _ in range(max_pages):
        if token:
            params = {"verb": "ListRecords", "resumptionToken": token}
        else:
            from_ts = start_d if "T" in start_d else f"{start_d}T00:00:00Z"
            params = {
                "verb": "ListRecords",
                "metadataPrefix": "oai_dc",
                "from": from_ts,
            }
            if date_to:
                params["until"] = date_to if "T" in date_to else f"{date_to}T23:59:59Z"
        raw = http_get(base_url, params=params, timeout=30)
        root = ET.fromstring(raw)
        recs = root.findall(".//oai:record", ns)
        if not recs:
            break
        for rec in recs:
            header = rec.find("oai:header", ns)
            if header is not None and header.attrib.get("status") == "deleted":
                continue
            scanned += 1
            titles = [(el.text or "").strip() for el in rec.findall(".//dc:title", ns) if el.text]
            descs = [(el.text or "").strip() for el in rec.findall(".//dc:description", ns) if el.text]
            subjs = [(el.text or "").strip() for el in rec.findall(".//dc:subject", ns) if el.text]
            authors = [(el.text or "").strip() for el in rec.findall(".//dc:creator", ns) if el.text]
            dates = [(el.text or "").strip() for el in rec.findall(".//dc:date", ns) if el.text]
            idents = [(el.text or "").strip() for el in rec.findall(".//dc:identifier", ns) if el.text]

            hay = strip_accents(" ".join(titles + descs + subjs).lower())
            if kw_tokens and not all(tok in hay for tok in kw_tokens):
                continue

            doi = ""
            url = ""
            for ident in idents:
                if "10.1590/" in ident or "doi.org/" in ident:
                    doi = norm_doi(ident)
                if ident.startswith("http") and not url:
                    url = ident
            pub_date = dates[0] if dates else ""
            results.append({
                "source": "scielo_preprints",
                "doi": doi or None,
                "title": titles[0] if titles else "",
                "all_titles": titles,
                "authors": authors,
                "journal": "Preprint: SciELO Preprints",
                "year": extract_year(pub_date),
                "pub_date": pub_date,
                "subjects": subjs,
                "is_oa": True,
                "is_preprint": True,
                "abstract": descs[0] if descs else "",
                "url": f"https://doi.org/{doi}" if doi else url,
            })
            if len(results) >= limit:
                break
        if len(results) >= limit:
            break
        rt_el = root.find(".//oai:resumptionToken", ns)
        token = (rt_el.text or "").strip() if rt_el is not None and rt_el.text else None
        if not token:
            break

    return {
        "source": "scielo_preprints",
        "window": f"{start_d} to {end_d}",
        "scanned": scanned,
        "results": results[:limit],
    }


# ---------------------------------------------------------------------------
# WHO IRIS (DSpace 7 REST API)
# ---------------------------------------------------------------------------

def _iris_vals(md: Dict[str, Any], key: str) -> List[str]:
    return [item.get("value", "").strip() for item in (md.get(key) or []) if item.get("value")]


def _parse_who_iris_object(idx: Dict[str, Any]) -> Dict[str, Any]:
    md = idx.get("metadata") or {}
    titles = _iris_vals(md, "dc.title")
    authors = _iris_vals(md, "dc.contributor.author") or _iris_vals(md, "dc.publisher")
    dates = _iris_vals(md, "dc.date.issued") or _iris_vals(md, "dc.date.available")
    pub_date = dates[0] if dates else ""
    abstracts = _iris_vals(md, "dc.description.abstract") or _iris_vals(md, "dc.description")
    langs = _iris_vals(md, "dc.language.iso") or _iris_vals(md, "dc.language")
    mesh = _iris_vals(md, "dc.subject.mesh")
    uris = _iris_vals(md, "dc.identifier.uri")
    dois = _iris_vals(md, "dc.identifier.doi")
    doi = norm_doi(dois[0]) if dois else ""
    handle = idx.get("handle") or ""
    url = f"https://iris.who.int/handle/{handle}" if handle else (uris[0] if uris else "")
    return {
        "source": "who_iris",
        "uuid": idx.get("uuid"),
        "handle": handle or None,
        "doi": doi or None,
        "title": titles[0] if titles else (idx.get("name") or ""),
        "authors": authors,
        "journal": (_iris_vals(md, "dc.publisher") or ["World Health Organization"])[0],
        "year": extract_year(pub_date),
        "pub_date": pub_date,
        "language": langs[0] if langs else None,
        "mesh_terms": mesh,
        "is_oa": True,
        "is_preprint": False,
        "is_grey_lit": True,
        "abstract": abstracts[0] if abstracts else "",
        "url": url,
    }


def search_who_iris(
    query: str,
    limit: int = 10,
    language: Optional[str] = None,
    sort: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"query": query, "size": limit, "dsoType": "item"}
    if language:
        params["f.language"] = f"{language},equals"
    if sort in ("date", "pub_date"):
        params["sort"] = "dc.date.issued,DESC"
    data = http_get_json("https://iris.who.int/server/api/discover/search/objects", params=params, timeout=25)
    sr = (data.get("_embedded") or {}).get("searchResult") or {}
    objs = (sr.get("_embedded") or {}).get("objects") or []
    total = (sr.get("page") or {}).get("totalElements", len(objs))
    results = []
    for obj in objs:
        idx = (obj.get("_embedded") or {}).get("indexableObject")
        if idx:
            results.append(_parse_who_iris_object(idx))
    return {"source": "who_iris", "total": total, "results": results}


def get_who_iris_item(uuid: str) -> Dict[str, Any]:
    uid = uuid.strip()
    item = http_get_json(f"https://iris.who.int/server/api/core/items/{urllib.parse.quote(uid)}", timeout=25)
    record = _parse_who_iris_object(item)
    files: List[Dict[str, Any]] = []
    try:
        bundles = http_get_json(
            f"https://iris.who.int/server/api/core/items/{urllib.parse.quote(uid)}/bundles",
            timeout=25,
        )
        for b in (bundles.get("_embedded") or {}).get("bundles") or []:
            if b.get("name") == "ORIGINAL":
                bs_href = ((b.get("_links") or {}).get("bitstreams") or {}).get("href")
                if bs_href:
                    bs_data = http_get_json(bs_href, timeout=25)
                    for bs in (bs_data.get("_embedded") or {}).get("bitstreams") or []:
                        content_url = ((bs.get("_links") or {}).get("content") or {}).get("href")
                        if content_url:
                            files.append({
                                "name": bs.get("name"),
                                "size_bytes": bs.get("sizeBytes"),
                                "pdf_url": content_url,
                            })
    except Exception:
        pass
    record["files"] = files
    if files:
        record["oa_url"] = files[0]["pdf_url"]
    return {"source": "who_iris", "record": record}


# ---------------------------------------------------------------------------
# arXiv (Atom 1.0 XML API)
# ---------------------------------------------------------------------------

def search_arxiv(
    query: str,
    limit: int = 10,
    category: Optional[str] = None,
    sort: str = "relevance",
) -> Dict[str, Any]:
    q = query.strip()
    has_field = bool(re.search(r"\b(all|ti|au|abs|co|jr|cat|rn|id):", q))
    has_bool = bool(re.search(r"\b(AND|OR|ANDNOT)\b", q)) or '"' in q
    if has_field:
        core_q = q
    elif has_bool:
        core_q = f"all:{q}"
    else:
        tokens = [t for t in q.split() if t]
        core_q = " AND ".join(f"all:{t}" for t in tokens) if tokens else f"all:{q}"
    search_q = f"cat:{category.strip()} AND ({core_q})" if category else core_q

    sort_by = "submittedDate" if sort in ("date", "pub_date") else "relevance"
    params = {
        "search_query": search_q,
        "start": 0,
        "max_results": limit,
        "sortBy": sort_by,
        "sortOrder": "descending",
    }
    raw = http_get("https://export.arxiv.org/api/query", params=params, timeout=25)
    root = ET.fromstring(raw)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
        "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
    }
    total_el = root.find("opensearch:totalResults", ns)
    total = int(total_el.text) if total_el is not None and (total_el.text or "").isdigit() else 0

    results = []
    for entry in root.findall("atom:entry", ns):
        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ns) or "")).strip()
        if title.lower() == "error":
            continue
        entry_id = (entry.findtext("atom:id", "", ns) or "").strip()
        arxiv_id = entry_id.split("/abs/")[-1] if "/abs/" in entry_id else entry_id
        published = (entry.findtext("atom:published", "", ns) or "").strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", "", ns) or "")).strip()
        authors = [
            (a.findtext("atom:name", "", ns) or "").strip()
            for a in entry.findall("atom:author", ns)
            if (a.findtext("atom:name", "", ns) or "").strip()
        ]
        doi_el = entry.find("arxiv:doi", ns)
        doi = norm_doi(doi_el.text) if doi_el is not None and doi_el.text else ""
        prim_el = entry.find("arxiv:primary_category", ns)
        primary_cat = prim_el.attrib.get("term") if prim_el is not None else None
        cats = [c.attrib.get("term") for c in entry.findall("atom:category", ns) if c.attrib.get("term")]
        pdf_url = None
        for lk in entry.findall("atom:link", ns):
            if lk.attrib.get("title") == "pdf" or lk.attrib.get("type") == "application/pdf":
                pdf_url = lk.attrib.get("href")
                break
        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
        journal_ref_el = entry.find("arxiv:journal_ref", ns)
        journal_ref = (journal_ref_el.text or "").strip() if journal_ref_el is not None and journal_ref_el.text else None
        results.append({
            "source": "arxiv",
            "arxiv_id": arxiv_id,
            "doi": doi or None,
            "title": title,
            "authors": authors,
            "journal": f"Preprint: arXiv ({primary_cat})" if primary_cat else "Preprint: arXiv",
            "journal_ref": journal_ref,
            "category": primary_cat,
            "categories": cats,
            "year": extract_year(published),
            "pub_date": published[:10] if published else "",
            "is_oa": True,
            "is_preprint": True,
            "oa_url": pdf_url,
            "abstract": summary,
            "url": f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else entry_id,
        })
    return {"source": "arxiv", "total": total or len(results), "results": results}


# ---------------------------------------------------------------------------
# DOAJ (Directory of Open Access Journals — Search API v4)
# ---------------------------------------------------------------------------

def search_doaj(
    query: str,
    limit: int = 10,
    sort: Optional[str] = None,
) -> Dict[str, Any]:
    encoded_q = urllib.parse.quote(query.strip(), safe="")
    params: Dict[str, Any] = {"pageSize": limit, "page": 1}
    if sort in ("date", "pub_date"):
        params["sort"] = "bibjson.year:desc"
    data = http_get_json(f"https://doaj.org/api/search/articles/{encoded_q}", params=params, timeout=25)
    results = []
    for item in data.get("results") or []:
        b = item.get("bibjson") or {}
        doi = ""
        for ident in b.get("identifier") or []:
            if (ident.get("type") or "").lower() == "doi":
                doi = norm_doi(ident.get("id"))
                break
        authors = [a.get("name", "").strip() for a in (b.get("author") or []) if a.get("name")]
        j = b.get("journal") or {}
        langs = j.get("language") or []
        ft_url = ""
        for lk in b.get("link") or []:
            if lk.get("type") == "fulltext" and lk.get("url"):
                ft_url = lk["url"]
                break
        year = extract_year(b.get("year"))
        results.append({
            "source": "doaj",
            "doaj_id": item.get("id"),
            "doi": doi or None,
            "title": (b.get("title") or "").strip(),
            "authors": authors,
            "journal": j.get("title") or "",
            "year": year,
            "language": langs[0] if langs else None,
            "is_oa": True,
            "oa_url": ft_url or None,
            "is_preprint": False,
            "abstract": clean_html(b.get("abstract")),
            "url": f"https://doi.org/{doi}" if doi else (ft_url or f"https://doaj.org/article/{item.get('id', '')}"),
        })
    return {"source": "doaj", "total": data.get("total", len(results)), "results": results}


# ---------------------------------------------------------------------------
# HAL Open Archive (Solr JSON API)
# ---------------------------------------------------------------------------

def search_hal(
    query: str,
    limit: int = 10,
    language: Optional[str] = None,
    sort: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "q": query,
        "rows": limit,
        "wt": "json",
        "fl": "docid,title_s,authFullName_s,producedDateY_i,doiId_s,uri_s,journalTitle_s,abstract_s,docType_s,language_s,fileMain_s",
    }
    if language:
        params["fq"] = f"language_s:{language.strip().lower()}"
    if sort in ("date", "pub_date"):
        params["sort"] = "producedDateY_i desc"
    data = http_get_json("https://api.archives-ouvertes.fr/search/", params=params, timeout=25)
    resp = data.get("response") or {}
    docs = resp.get("docs") or []
    results = []
    for d in docs:
        doi = norm_doi(d.get("doiId_s"))
        titles = d.get("title_s") or []
        title = titles[0] if isinstance(titles, list) and titles else str(titles or "")
        abstracts = d.get("abstract_s") or []
        abstract = abstracts[0] if isinstance(abstracts, list) and abstracts else str(abstracts or "")
        langs = d.get("language_s") or []
        lang = langs[0] if isinstance(langs, list) and langs else (langs or None)
        doc_type = d.get("docType_s") or ""
        file_main = d.get("fileMain_s")
        uri = d.get("uri_s") or ""
        results.append({
            "source": "hal",
            "hal_id": d.get("docid"),
            "doi": doi or None,
            "title": title,
            "authors": d.get("authFullName_s") or [],
            "journal": d.get("journalTitle_s") or (f"HAL ({doc_type})" if doc_type else "HAL"),
            "doc_type": doc_type,
            "year": d.get("producedDateY_i"),
            "language": lang,
            "is_oa": bool(file_main),
            "oa_url": file_main,
            "is_preprint": doc_type in ("UNDEFINED", "PREPRINT"),
            "abstract": clean_html(abstract),
            "url": f"https://doi.org/{doi}" if doi else uri,
        })
    return {"source": "hal", "total": resp.get("numFound", len(results)), "results": results}


# ---------------------------------------------------------------------------
# Zenodo (REST API)
# ---------------------------------------------------------------------------

def search_zenodo(
    query: str,
    limit: int = 10,
    resource_type: Optional[str] = None,
    sort: str = "bestmatch",
) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "q": query,
        "size": limit,
        "sort": "mostrecent" if sort in ("date", "pub_date", "mostrecent") else "bestmatch",
    }
    if resource_type:
        params["type"] = resource_type.strip().lower()
    data = http_get_json("https://zenodo.org/api/records", params=params, timeout=25)
    hits_block = data.get("hits") or {}
    hits = hits_block.get("hits") or []
    results = []
    for h in hits:
        md = h.get("metadata") or {}
        doi = norm_doi(h.get("doi") or md.get("doi"))
        creators = [c.get("name", "").strip() for c in (md.get("creators") or []) if c.get("name")]
        rt = md.get("resource_type") or {}
        rt_title = rt.get("title") or rt.get("type") or "Zenodo record"
        pub_date = md.get("publication_date") or ""
        links = h.get("links") or {}
        files = h.get("files") or []
        pdf_url = None
        for f in files:
            lk = (f.get("links") or {}).get("self")
            if lk and (f.get("key") or "").lower().endswith(".pdf"):
                pdf_url = lk
                break
        if not pdf_url and files:
            pdf_url = (files[0].get("links") or {}).get("self")
        access = (md.get("access_right") or "").lower()
        results.append({
            "source": "zenodo",
            "zenodo_id": h.get("id"),
            "doi": doi or None,
            "title": md.get("title") or h.get("title") or "",
            "authors": creators,
            "journal": f"Zenodo ({rt_title})",
            "resource_type": rt.get("type"),
            "resource_subtype": rt.get("subtype"),
            "year": extract_year(pub_date),
            "pub_date": pub_date,
            "is_oa": access == "open",
            "oa_url": pdf_url,
            "is_preprint": rt.get("subtype") == "preprint",
            "is_grey_lit": rt.get("type") in ("dataset", "software", "poster", "presentation", "other") or rt.get("subtype") in ("report", "workingpaper", "deliverable", "technicalnote"),
            "abstract": clean_html(md.get("description")),
            "url": f"https://doi.org/{doi}" if doi else (links.get("self_html") or ""),
        })
    return {"source": "zenodo", "total": hits_block.get("total", len(results)), "results": results}


# ---------------------------------------------------------------------------
# ClinicalTrials.gov (REST API v2)
# ---------------------------------------------------------------------------

def _parse_ctgov_study(study: Dict[str, Any]) -> Dict[str, Any]:
    ps = study.get("protocolSection") or {}
    ident = ps.get("identificationModule") or {}
    status_m = ps.get("statusModule") or {}
    sponsor_m = ps.get("sponsorCollaboratorsModule") or {}
    desc_m = ps.get("descriptionModule") or {}
    cond_m = ps.get("conditionsModule") or {}
    design_m = ps.get("designModule") or {}
    arms_m = ps.get("armsInterventionsModule") or {}
    loc_m = ps.get("contactsLocationsModule") or {}

    nct_id = ident.get("nctId") or ""
    sec_ids = [
        s.get("id") for s in (ident.get("secondaryIdInfos") or []) if s.get("id")
    ]
    org_id = (ident.get("orgStudyIdInfo") or {}).get("id")
    if org_id:
        sec_ids.append(org_id)

    interventions = [
        f"{iv.get('type', '')}: {iv.get('name', '')}".strip(": ")
        for iv in (arms_m.get("interventions") or [])
        if iv.get("name")
    ]
    countries = sorted({
        loc.get("country") for loc in (loc_m.get("locations") or []) if loc.get("country")
    })
    enrollment_info = design_m.get("enrollmentInfo") or {}
    start_date = (status_m.get("startDateStruct") or {}).get("date") or ""
    comp_date = (
        (status_m.get("primaryCompletionDateStruct") or {}).get("date")
        or (status_m.get("completionDateStruct") or {}).get("date")
        or ""
    )
    return {
        "record_type": "trial",
        "source": "clinicaltrials",
        "registry_id": nct_id,
        "secondary_ids": sec_ids,
        "doi": None,
        "title": ident.get("briefTitle") or ident.get("officialTitle") or "",
        "official_title": ident.get("officialTitle") or None,
        "acronym": ident.get("acronym") or None,
        "status": status_m.get("overallStatus") or "",
        "study_type": design_m.get("studyType") or "",
        "phases": design_m.get("phases") or [],
        "enrollment": enrollment_info.get("count"),
        "conditions": cond_m.get("conditions") or [],
        "interventions": interventions,
        "sponsor": (sponsor_m.get("leadSponsor") or {}).get("name") or "",
        "countries": countries,
        "start_date": start_date,
        "completion_date": comp_date,
        "year": extract_year(start_date),
        "has_results": bool(study.get("hasResults")),
        "summary": desc_m.get("briefSummary") or "",
        "url": f"https://clinicaltrials.gov/study/{nct_id}" if nct_id else "",
    }


def search_clinicaltrials(
    query: Optional[str] = None,
    condition: Optional[str] = None,
    intervention: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"pageSize": limit, "countTotal": "true"}
    if query:
        params["query.term"] = query
    if condition:
        params["query.cond"] = condition
    if intervention:
        params["query.intr"] = intervention
    if status:
        params["filter.overallStatus"] = status.upper()
    data = http_get_json("https://clinicaltrials.gov/api/v2/studies", params=params, timeout=25)
    studies = data.get("studies") or []
    return {
        "source": "clinicaltrials",
        "total": data.get("totalCount", len(studies)),
        "results": [_parse_ctgov_study(s) for s in studies],
    }


def get_clinicaltrial(nct_id: str) -> Dict[str, Any]:
    nid = nct_id.strip().upper()
    study = http_get_json(f"https://clinicaltrials.gov/api/v2/studies/{urllib.parse.quote(nid)}", timeout=25)
    record = _parse_ctgov_study(study)
    outcomes = (study.get("protocolSection") or {}).get("outcomesModule") or {}
    record["primary_outcomes"] = [
        {"measure": o.get("measure"), "timeFrame": o.get("timeFrame")}
        for o in (outcomes.get("primaryOutcomes") or [])
    ]
    record["secondary_outcomes"] = [
        {"measure": o.get("measure"), "timeFrame": o.get("timeFrame")}
        for o in (outcomes.get("secondaryOutcomes") or [])
    ]
    return {"source": "clinicaltrials", "record": record}


# ---------------------------------------------------------------------------
# ISRCTN Registry (XML API)
# ---------------------------------------------------------------------------

def search_isrctn(query: str, limit: int = 10) -> Dict[str, Any]:
    raw = http_get(
        "https://www.isrctn.com/api/query/format/default",
        params={"q": query, "limit": limit},
        timeout=25,
    )
    root = ET.fromstring(raw)
    ns = {"is": "http://www.67bricks.com/isrctn"}
    total_attr = root.attrib.get("totalCount", "")
    total = int(total_attr) if total_attr.isdigit() else 0

    results = []
    for ft in root.findall("is:fullTrial", ns):
        tr = ft.find("is:trial", ns)
        if tr is None:
            continue
        reg_id = tr.attrib.get("publicIdentifierCanonical") or ""
        if not reg_id:
            num = (tr.findtext("is:isrctn", "", ns) or "").strip()
            reg_id = f"ISRCTN{num}" if num else ""

        desc = tr.find("is:trialDescription", ns)
        ext = tr.find("is:externalRefs", ns)
        design = tr.find("is:trialDesign", ns)
        parts = tr.find("is:participants", ns)
        conds_el = tr.find("is:conditions", ns)
        ivs_el = tr.find("is:interventions", ns)

        title = (desc.findtext("is:title", "", ns) or "").strip() if desc is not None else ""
        sci_title = (desc.findtext("is:scientificTitle", "", ns) or "").strip() if desc is not None else ""
        acronym = (desc.findtext("is:acronym", "", ns) or "").strip() if desc is not None else ""
        summary = (
            (desc.findtext("is:plainEnglishSummary", "", ns) or desc.findtext("is:studyHypothesis", "", ns) or "").strip()
            if desc is not None else ""
        )

        doi = norm_doi(ext.findtext("is:doi", "", ns)) if ext is not None else ""
        nct_ref = (ext.findtext("is:clinicalTrialsGovNumber", "", ns) or "").strip().upper() if ext is not None else ""
        eudract = (ext.findtext("is:eudraCTNumber", "", ns) or "").strip() if ext is not None else ""
        sec_ids = [x for x in (nct_ref, eudract) if x]

        study_type = (design.findtext("is:primaryStudyDesign", "", ns) or "").strip() if design is not None else ""
        start_date = (design.findtext("is:overallStartDate", "", ns) or "").strip()[:10] if design is not None else ""
        end_date = (design.findtext("is:overallEndDate", "", ns) or "").strip()[:10] if design is not None else ""
        status = (design.findtext("is:recruitmentStatus", "", ns) or "").strip() if design is not None else ""

        enrol_raw = (parts.findtext("is:targetEnrolment", "", ns) or "").strip() if parts is not None else ""
        enrol = int(enrol_raw) if enrol_raw.isdigit() else None
        countries = [
            (c.text or "").strip()
            for c in (parts.findall(".//is:country", ns) if parts is not None else [])
            if c.text and c.text.strip()
        ]
        conditions = [
            (c.findtext("is:description", "", ns) or (c.text or "")).strip()
            for c in (conds_el.findall("is:condition", ns) if conds_el is not None else [])
            if (c.findtext("is:description", "", ns) or (c.text or "")).strip()
        ]
        interventions = [
            (iv.findtext("is:description", "", ns) or (iv.text or "")).strip()
            for iv in (ivs_el.findall("is:intervention", ns) if ivs_el is not None else [])
            if (iv.findtext("is:description", "", ns) or (iv.text or "")).strip()
        ]
        sponsors = [
            (sp.findtext("is:organisation", "", ns) or "").strip()
            for sp in ft.findall("is:sponsor", ns)
            if (sp.findtext("is:organisation", "", ns) or "").strip()
        ]

        results.append({
            "record_type": "trial",
            "source": "isrctn",
            "registry_id": reg_id,
            "nct_id": nct_ref or None,
            "secondary_ids": sec_ids,
            "doi": doi or None,
            "title": title or sci_title,
            "official_title": sci_title or None,
            "acronym": acronym or None,
            "status": status,
            "study_type": study_type,
            "phases": [],
            "enrollment": enrol,
            "conditions": conditions,
            "interventions": interventions[:5],
            "sponsor": sponsors[0] if sponsors else "",
            "countries": sorted(set(countries)),
            "start_date": start_date,
            "completion_date": end_date,
            "year": extract_year(start_date or tr.attrib.get("publicIdentifierDateAssigned", "")),
            "has_results": bool(tr.findtext(".//is:results/is:basicReport", "", ns)),
            "summary": summary[:1200],
            "url": f"https://www.isrctn.com/{reg_id}" if reg_id else "",
        })
    return {"source": "isrctn", "total": total or len(results), "results": results}


# ---------------------------------------------------------------------------
# Parallel multi-registry clinical trial search + cross-registry deduplication
# ---------------------------------------------------------------------------

def multi_trials_search(
    query: str,
    sources: List[str],
    limit: int = 10,
    condition: Optional[str] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    def _run_one(src: str) -> Tuple[str, Dict[str, Any]]:
        try:
            if src == "clinicaltrials":
                return src, search_clinicaltrials(query=query, condition=condition, status=status, limit=limit)
            if src == "isrctn":
                q = f"{query} {condition}".strip() if condition else query
                return src, search_isrctn(q, limit=limit)
            return src, {"source": src, "error": f"Unknown trial registry: {src}", "results": []}
        except Exception as e:
            return src, {"source": src, "error": str(e), "results": []}

    raw_by_source: Dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(sources), 4)) as ex:
        futs = [ex.submit(_run_one, s.strip().lower()) for s in sources if s.strip()]
        for fut in concurrent.futures.as_completed(futs):
            src, res = fut.result()
            raw_by_source[src] = res

    deduped: List[Dict[str, Any]] = []
    by_id: Dict[str, Dict[str, Any]] = {}
    by_title: Dict[str, Dict[str, Any]] = {}
    counts: Dict[str, Any] = {}
    errors: Dict[str, str] = {}

    for src in sources:
        s = src.strip().lower()
        res = raw_by_source.get(s, {})
        if res.get("error"):
            errors[s] = res["error"]
        items = res.get("results", [])
        counts[s] = {"returned": len(items), "total": res.get("total", len(items))}
        for rec in items:
            keys = set()
            if rec.get("registry_id"):
                keys.add(rec["registry_id"].upper())
            if rec.get("nct_id"):
                keys.add(rec["nct_id"].upper())
            for sid in rec.get("secondary_ids") or []:
                m = re.search(r"\b(NCT\d{8}|ISRCTN\d+)\b", str(sid).upper())
                if m:
                    keys.add(m.group(1))
            nt = norm_title(rec.get("title"))

            existing = None
            for k in keys:
                if k in by_id:
                    existing = by_id[k]
                    break
            if existing is None and nt and nt in by_title:
                existing = by_title[nt]

            if existing is not None:
                if s not in existing["sources"]:
                    existing["sources"].append(s)
                if rec.get("registry_id") and rec["registry_id"] != existing.get("registry_id"):
                    existing.setdefault("linked_registry_ids", []).append(rec["registry_id"])
                for k in keys:
                    by_id[k] = existing
            else:
                merged = dict(rec)
                merged["sources"] = [s]
                deduped.append(merged)
                for k in keys:
                    by_id[k] = merged
                if nt:
                    by_title[nt] = merged

    return {
        "query": query,
        "registries_queried": list(counts.keys()),
        "per_registry": counts,
        "errors": errors,
        "deduplicated_count": len(deduped),
        "results": deduped,
    }


# ---------------------------------------------------------------------------
# Parallel multi-database literature search + DOI/title deduplication
# ---------------------------------------------------------------------------

def multi_search(
    query: str,
    sources: List[str],
    limit: int = 10,
    oa_filter: Optional[str] = None,
    sort: str = "relevance",
    recent_days: int = 60,
) -> Dict[str, Any]:
    def _run_one(src: str) -> Tuple[str, Dict[str, Any]]:
        try:
            if src == "pubmed":
                return src, search_pubmed(query, limit=limit, sort=sort)
            if src == "europe-pmc":
                return src, search_europe_pmc(query, limit=limit, sort=sort)
            if src == "openalex":
                return src, search_openalex(query, limit=limit, oa_filter=oa_filter, sort=sort)
            if src == "crossref":
                return src, search_crossref(query, limit=limit)
            if src == "semantic-scholar":
                return src, search_semantic_scholar(query, limit=limit)
            if src == "medrxiv":
                return src, search_preprints(server="medrxiv", recent_days=recent_days, keywords=query, limit=limit)
            if src == "biorxiv":
                return src, search_preprints(server="biorxiv", recent_days=recent_days, keywords=query, limit=limit)
            if src == "scielo":
                return src, search_scielo_preprints(keywords=query, recent_days=recent_days, limit=limit)
            if src == "who-iris":
                return src, search_who_iris(query, limit=limit, sort=sort)
            if src == "arxiv":
                return src, search_arxiv(query, limit=limit, sort=sort)
            if src == "doaj":
                return src, search_doaj(query, limit=limit, sort=sort)
            if src == "hal":
                return src, search_hal(query, limit=limit, sort=sort)
            if src == "zenodo":
                return src, search_zenodo(query, limit=limit, sort=sort)
            return src, {"source": src, "error": f"Unknown source: {src}", "results": []}
        except Exception as e:
            return src, {"source": src, "error": str(e), "results": []}

    raw_by_source: Dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(sources), 8)) as ex:
        futs = [ex.submit(_run_one, s.strip().lower()) for s in sources if s.strip()]
        for fut in concurrent.futures.as_completed(futs):
            src, res = fut.result()
            raw_by_source[src] = res

    deduped: List[Dict[str, Any]] = []
    by_doi: Dict[str, Dict[str, Any]] = {}
    by_ty: Dict[Tuple[str, Any], Dict[str, Any]] = {}
    counts: Dict[str, Any] = {}
    errors: Dict[str, str] = {}

    for src in sources:
        s = src.strip().lower()
        res = raw_by_source.get(s, {})
        if res.get("error"):
            errors[s] = res["error"]
        items = res.get("results", [])
        counts[s] = {"returned": len(items), "total": res.get("total", len(items))}
        for rec in items:
            d = norm_doi(rec.get("doi"))
            ty = (norm_title(rec.get("title")), rec.get("year"))
            existing = None
            if d and d in by_doi:
                existing = by_doi[d]
            elif ty[0] and ty in by_ty:
                existing = by_ty[ty]

            if existing is not None:
                if s not in existing["sources"]:
                    existing["sources"].append(s)
                for field in ("pmid", "pmcid", "doi", "abstract", "tldr", "oa_url", "cited_by_count", "influential_citations"):
                    if not existing.get(field) and rec.get(field):
                        existing[field] = rec[field]
                if rec.get("is_oa"):
                    existing["is_oa"] = True
                if rec.get("is_retracted"):
                    existing["is_retracted"] = True
            else:
                merged = dict(rec)
                merged["sources"] = [s]
                deduped.append(merged)
                if d:
                    by_doi[d] = merged
                if ty[0]:
                    by_ty[ty] = merged

    return {
        "query": query,
        "databases_queried": list(counts.keys()),
        "per_database": counts,
        "errors": errors,
        "deduplicated_count": len(deduped),
        "results": deduped,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _ensure_utf8_stdio() -> None:
    """Force UTF-8 stdout/stderr so non-ASCII JSON never crashes on Windows cp1252 consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if encoding != "utf8":
            reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Multi-database scientific literature and trial registry search CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("multi", help="Run parallel search across multiple literature databases with deduplication")
    p.add_argument("query")
    p.add_argument(
        "--sources",
        default="pubmed,europe-pmc,openalex",
        help="Comma-separated: pubmed,europe-pmc,openalex,crossref,semantic-scholar,medrxiv,biorxiv,scielo,who-iris,arxiv,doaj,hal,zenodo",
    )
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--oa-filter", default=None, help="OpenAlex filter string (e.g. publication_year:2020-2026,open_access.is_oa:true)")
    p.add_argument("--sort", default="relevance", choices=["relevance", "pub_date", "cited"])
    p.add_argument("--recent-days", type=int, default=60)

    p = sub.add_parser("pubmed", help="Search PubMed via NCBI E-utilities")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--sort", default="relevance", choices=["relevance", "pub_date"])
    p.add_argument("--date-from", default=None, help="YYYY/MM/DD")
    p.add_argument("--date-to", default=None, help="YYYY/MM/DD")
    p.add_argument("--abstracts", action="store_true")

    p = sub.add_parser("pubmed-meta", help="Fetch full PubMed XML metadata for PMID(s)")
    p.add_argument("pmids", nargs="+")

    p = sub.add_parser("pubmed-fulltext", help="Fetch PMC full text XML as clean text")
    p.add_argument("pmcid")
    p.add_argument("--max-chars", type=int, default=25000)

    p = sub.add_parser("pubmed-related", help="Find related PubMed articles for a seed PMID")
    p.add_argument("pmid")
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("convert-ids", help="Convert between PMID, PMCID, and DOI")
    p.add_argument("ids", nargs="+")

    p = sub.add_parser("europe-pmc", help="Search Europe PMC")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--sort", default=None, choices=[None, "relevance", "cited", "pub_date"])
    p.add_argument("--oa-only", action="store_true")

    p = sub.add_parser("europe-pmc-fulltext", help="Fetch full text XML from Europe PMC by PMCID")
    p.add_argument("pmcid")
    p.add_argument("--max-chars", type=int, default=25000)

    p = sub.add_parser("crossref", help="Search Crossref works")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--filter", dest="cr_filter", default=None)
    p.add_argument("--sort", default=None)

    p = sub.add_parser("doi", help="Fetch full metadata for a DOI (Crossref or bioRxiv/medRxiv)")
    p.add_argument("doi")

    p = sub.add_parser("openalex", help="Search OpenAlex works")
    p.add_argument("query", nargs="?", default=None)
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--filter", dest="oa_filter", default=None)
    p.add_argument("--sort", default=None, choices=[None, "relevance", "cited", "pub_date"])

    p = sub.add_parser("openalex-author", help="Look up author profile on OpenAlex")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=5)

    p = sub.add_parser("semantic-scholar", help="Search Semantic Scholar")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("citations", help="Forward citations for a DOI or Semantic Scholar paper ID")
    p.add_argument("identifier")
    p.add_argument("--limit", type=int, default=20)

    p = sub.add_parser("preprints", help="Browse/filter bioRxiv or medRxiv preprints by date/category/keywords")
    p.add_argument("--server", default="medrxiv", choices=["medrxiv", "biorxiv"])
    p.add_argument("--recent-days", type=int, default=30)
    p.add_argument("--date-from", default=None, help="YYYY-MM-DD")
    p.add_argument("--date-to", default=None, help="YYYY-MM-DD")
    p.add_argument("--category", default=None)
    p.add_argument("--keywords", default=None)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--max-pages", type=int, default=3)

    p = sub.add_parser("preprint-doi", help="Fetch metadata for a bioRxiv/medRxiv preprint DOI")
    p.add_argument("doi")
    p.add_argument("--server", default=None, choices=[None, "medrxiv", "biorxiv"])

    p = sub.add_parser("preprints-published", help="Find bioRxiv/medRxiv preprints published in peer-reviewed journals")
    p.add_argument("--server", default="medrxiv", choices=["medrxiv", "biorxiv"])
    p.add_argument("--recent-days", type=int, default=30)
    p.add_argument("--date-from", default=None)
    p.add_argument("--date-to", default=None)
    p.add_argument("--limit", type=int, default=20)

    p = sub.add_parser("scielo-preprints", help="Harvest and filter SciELO Preprints via OAI-PMH")
    p.add_argument("--keywords", default=None)
    p.add_argument("--recent-days", type=int, default=60)
    p.add_argument("--date-from", default=None)
    p.add_argument("--date-to", default=None)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--max-pages", type=int, default=3)

    # New literature & grey-literature sources
    p = sub.add_parser("who-iris", help="Search WHO IRIS (guidelines, technical reports, policy briefs)")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--language", default=None, help="ISO code e.g. en, fr, es, pt")
    p.add_argument("--sort", default=None, choices=[None, "relevance", "pub_date"])

    p = sub.add_parser("who-iris-item", help="Fetch full WHO IRIS record and direct PDF bitstream URLs by UUID")
    p.add_argument("uuid")

    p = sub.add_parser("arxiv", help="Search arXiv preprints (stat.ME, stat.AP, stat.ML, cs.LG, q-bio, etc.)")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--category", default=None, help="arXiv category e.g. stat.ME, cs.LG, q-bio")
    p.add_argument("--sort", default="relevance", choices=["relevance", "pub_date"])

    p = sub.add_parser("doaj", help="Search DOAJ peer-reviewed open-access journals")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--sort", default=None, choices=[None, "relevance", "pub_date"])

    p = sub.add_parser("hal", help="Search HAL Open Archive (Francophone & global-health research)")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--language", default=None, help="Language code e.g. fr, en, es, pt")
    p.add_argument("--sort", default=None, choices=[None, "relevance", "pub_date"])

    p = sub.add_parser("zenodo", help="Search Zenodo (protocols, datasets, software, grey literature)")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--type", dest="resource_type", default=None, help="publication, dataset, software, poster, presentation, other")
    p.add_argument("--sort", default="bestmatch", choices=["bestmatch", "pub_date", "mostrecent"])

    # Clinical trial registries
    p = sub.add_parser("clinicaltrials", help="Search ClinicalTrials.gov (REST API v2)")
    p.add_argument("query", nargs="?", default=None)
    p.add_argument("--condition", default=None)
    p.add_argument("--intervention", default=None)
    p.add_argument("--status", default=None, help="e.g. RECRUITING, COMPLETED, ACTIVE_NOT_RECRUITING")
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("trial-id", help="Fetch full ClinicalTrials.gov record and outcomes by NCT ID")
    p.add_argument("nct_id")

    p = sub.add_parser("isrctn", help="Search ISRCTN clinical trial registry")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)

    p = sub.add_parser("trials", help="Parallel search across clinical trial registries with cross-ID deduplication")
    p.add_argument("query")
    p.add_argument("--sources", default="clinicaltrials,isrctn", help="Comma-separated: clinicaltrials,isrctn")
    p.add_argument("--condition", default=None)
    p.add_argument("--status", default=None)
    p.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()

    try:
        if args.cmd == "multi":
            out = multi_search(
                args.query,
                sources=args.sources.split(","),
                limit=args.limit,
                oa_filter=args.oa_filter,
                sort=args.sort,
                recent_days=args.recent_days,
            )
        elif args.cmd == "pubmed":
            out = search_pubmed(args.query, args.limit, args.sort, args.date_from, args.date_to, args.abstracts)
        elif args.cmd == "pubmed-meta":
            out = {"source": "pubmed", "results": fetch_pubmed_xml_records(args.pmids)}
        elif args.cmd == "pubmed-fulltext":
            out = get_pubmed_fulltext(args.pmcid, args.max_chars)
        elif args.cmd == "pubmed-related":
            out = find_related_pubmed(args.pmid, args.limit)
        elif args.cmd == "convert-ids":
            out = convert_pubmed_ids(args.ids)
        elif args.cmd == "europe-pmc":
            out = search_europe_pmc(args.query, args.limit, args.sort, args.oa_only)
        elif args.cmd == "europe-pmc-fulltext":
            out = fetch_europe_pmc_fulltext(args.pmcid, args.max_chars)
        elif args.cmd == "crossref":
            out = search_crossref(args.query, args.limit, args.cr_filter, args.sort)
        elif args.cmd == "doi":
            out = fetch_doi_metadata(args.doi)
        elif args.cmd == "openalex":
            out = search_openalex(args.query, args.limit, args.oa_filter, args.sort)
        elif args.cmd == "openalex-author":
            out = get_openalex_author(args.query, args.limit)
        elif args.cmd == "semantic-scholar":
            out = search_semantic_scholar(args.query, args.limit)
        elif args.cmd == "citations":
            out = get_paper_citations(args.identifier, args.limit)
        elif args.cmd == "preprints":
            out = search_preprints(
                args.server, args.recent_days, args.date_from, args.date_to,
                args.category, args.keywords, args.limit, args.max_pages,
            )
        elif args.cmd == "preprint-doi":
            out = get_preprint(args.doi, args.server)
        elif args.cmd == "preprints-published":
            out = search_published_preprints(args.server, args.recent_days, args.date_from, args.date_to, args.limit)
        elif args.cmd == "scielo-preprints":
            out = search_scielo_preprints(
                args.keywords, args.recent_days, args.date_from, args.date_to, args.limit, args.max_pages,
            )
        elif args.cmd == "who-iris":
            out = search_who_iris(args.query, args.limit, args.language, args.sort)
        elif args.cmd == "who-iris-item":
            out = get_who_iris_item(args.uuid)
        elif args.cmd == "arxiv":
            out = search_arxiv(args.query, args.limit, args.category, args.sort)
        elif args.cmd == "doaj":
            out = search_doaj(args.query, args.limit, args.sort)
        elif args.cmd == "hal":
            out = search_hal(args.query, args.limit, args.language, args.sort)
        elif args.cmd == "zenodo":
            out = search_zenodo(args.query, args.limit, args.resource_type, args.sort)
        elif args.cmd == "clinicaltrials":
            out = search_clinicaltrials(args.query, args.condition, args.intervention, args.status, args.limit)
        elif args.cmd == "trial-id":
            out = get_clinicaltrial(args.nct_id)
        elif args.cmd == "isrctn":
            out = search_isrctn(args.query, args.limit)
        elif args.cmd == "trials":
            out = multi_trials_search(args.query, args.sources.split(","), args.limit, args.condition, args.status)
        else:
            raise ValueError(f"Unknown command: {args.cmd}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"error": str(exc), "cmd": args.cmd}, ensure_ascii=False, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

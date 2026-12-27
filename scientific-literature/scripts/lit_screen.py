#!/usr/bin/env python3
"""
Zero-dependency scientific literature screening CLI powered by Gemini Decision 2
(POST https://generativelanguage.googleapis.com/v1beta/decisions).

Screens JSON outputs from `lit_search.py` (multi, pubmed, europe-pmc, openalex, etc.)
in parallel using calibrated `noul`, `choice`, and `score` questions with 0 output tokens,
and routes each record into AUTO-INCLUDE, HUMAN-REVIEW, or AUTO-EXCLUDE.
"""

import argparse
import concurrent.futures
import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_DECISION_GATE_SCRIPTS = Path(__file__).resolve().parents[2] / "decision-gate" / "scripts"
if str(_DECISION_GATE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_DECISION_GATE_SCRIPTS))

from decide import (  # noqa: E402
    API_URL,
    DEFAULT_MODEL,
    PRICE_PER_1M_INPUT_TOKENS,
    call_decisions_api,
    extract_records,
    load_json_auto,
    route_answers,
)


def build_default_questions(topic: str, criteria: List[str]) -> Dict[str, Any]:
    questions: Dict[str, Any] = {
        "matches_topic": {
            "type": "noul",
            "instructions": f"Does this paper directly address the following research topic: {topic}?",
        }
    }
    for idx, item in enumerate(criteria, 1):
        if "=" in item:
            k, instr = item.split("=", 1)
            key = k.strip()
            instr = instr.strip()
        else:
            key = f"criterion_{idx}"
            instr = item.strip()
        if key and instr:
            questions[key] = {"type": "noul", "instructions": instr}

    questions["study_design"] = {
        "type": "choice",
        "instructions": "What is the primary study or article design?",
        "criteria": {
            "cohort_or_observational": "Prospective or retrospective cohort, cross-sectional, case-control, or programmatic study.",
            "rct_or_trial": "Randomized controlled trial or interventional clinical trial.",
            "review_or_meta": "Systematic review, scoping review, narrative review, or meta-analysis.",
            "guideline_or_commentary": "Clinical guideline, policy brief, editorial, or commentary.",
            "other": "Protocol, case report, basic science, or unclear from title/abstract.",
        },
    }
    questions["relevance"] = {
        "type": "score",
        "instructions": f"Rate overall relevance to the research topic: {topic}.",
        "criteria": [
            "Irrelevant: unrelated topic or population.",
            "Tangential: mentions related concepts broadly without addressing the core question.",
            "Relevant: addresses key aspects of the population, intervention/exposure, or outcome.",
            "Core match: directly investigates the target research question and outcomes.",
        ],
    }
    return questions


def format_record(rec: Dict[str, Any]) -> str:
    title = rec.get("title") or ""
    year = rec.get("year") or rec.get("publication_year") or ""
    journal = rec.get("journal") or rec.get("venue") or rec.get("source") or ""
    abstract = rec.get("abstract") or rec.get("tldr") or ""
    parts = [f"Title: {title}", f"Year: {year}", f"Journal: {journal}"]
    if abstract:
        parts.append(f"Abstract: {abstract}")
    return "\n".join(parts)


def route_record(
    answers: Dict[str, Any],
    include_prob: float,
    exclude_prob: float,
    min_confidence: float,
    include_score: float,
    exclude_score: float,
) -> str:
    return route_answers(
        answers,
        {
            "include_prob": include_prob,
            "exclude_prob": exclude_prob,
            "min_confidence": min_confidence,
            "include_score": include_score,
            "exclude_score": exclude_score,
            "labels": {
                "accept": "AUTO-INCLUDE",
                "review": "HUMAN-REVIEW",
                "reject": "AUTO-EXCLUDE",
            },
        },
    )


def screen_one(
    idx: int,
    rec: Dict[str, Any],
    questions: Dict[str, Any],
    api_key: str,
    args: argparse.Namespace,
) -> Dict[str, Any]:
    text = format_record(rec)
    resp, dt_ms = call_decisions_api(text, questions, api_key=api_key, model=args.model, timeout=args.timeout)
    answers = resp.get("answers", {})
    usage = resp.get("usage", {})
    route = route_record(
        answers,
        include_prob=args.include_prob,
        exclude_prob=args.exclude_prob,
        min_confidence=args.min_confidence,
        include_score=args.include_score,
        exclude_score=args.exclude_score,
    )
    return {
        "index": idx,
        "title": rec.get("title") or "",
        "year": rec.get("year") or rec.get("publication_year"),
        "journal": rec.get("journal") or rec.get("venue") or "",
        "doi": rec.get("doi") or "",
        "pmid": rec.get("pmid") or "",
        "url": rec.get("url") or "",
        "source": rec.get("source") or "",
        "has_abstract": bool(rec.get("abstract")),
        "route": route,
        "answers": answers,
        "input_tokens": usage.get("total_input_tokens", 0),
        "output_tokens": usage.get("total_output_tokens", 0),
        "latency_ms": round(dt_ms),
    }


def write_csv(path: str, screened: List[Dict[str, Any]], questions: Dict[str, Any]) -> None:
    q_keys = list(questions.keys())
    fieldnames = ["index", "route", "year", "has_abstract", "title", "journal", "doi", "pmid", "url"]
    for k in q_keys:
        qtype = questions[k].get("type")
        if qtype == "noul":
            fieldnames.extend([f"{k}_p", f"{k}_conf"])
        elif qtype == "choice":
            fieldnames.extend([f"{k}_choice", f"{k}_conf"])
        elif qtype == "score":
            fieldnames.extend([f"{k}_score", f"{k}_conf"])
    fieldnames.extend(["input_tokens", "latency_ms"])

    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for item in screened:
            row = {
                "index": item["index"],
                "route": item["route"],
                "year": item["year"] or "",
                "has_abstract": "Y" if item["has_abstract"] else "N",
                "title": item["title"],
                "journal": item["journal"],
                "doi": item["doi"],
                "pmid": item["pmid"],
                "url": item["url"],
                "input_tokens": item["input_tokens"],
                "latency_ms": item["latency_ms"],
            }
            ans = item.get("answers", {})
            for k in q_keys:
                a = ans.get(k, {})
                qtype = questions[k].get("type")
                if qtype == "noul":
                    row[f"{k}_p"] = round(a.get("noul", 0.0), 4) if "noul" in a else ""
                    row[f"{k}_conf"] = round(a.get("confidence", 0.0), 4) if "confidence" in a else ""
                elif qtype == "choice":
                    row[f"{k}_choice"] = a.get("choice", "")
                    row[f"{k}_conf"] = round(a.get("confidence", 0.0), 4) if "confidence" in a else ""
                elif qtype == "score":
                    row[f"{k}_score"] = round(a.get("score", 0.0), 4) if "score" in a else ""
                    row[f"{k}_conf"] = round(a.get("confidence", 0.0), 4) if "confidence" in a else ""
            writer.writerow(row)


def _ensure_utf8_stdio() -> None:
    """Force UTF-8 stdout/stderr so non-ASCII JSON never crashes on Windows cp1252 consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if encoding != "utf8":
            reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="Screen scientific literature JSON from lit_search.py using gemini-decision-2."
    )
    parser.add_argument("--input", "-i", required=True, help="Input JSON file from lit_search.py (or '-' for stdin)")
    parser.add_argument("--topic", help="Research topic for auto-generated default screening rubric")
    parser.add_argument(
        "--criterion",
        action="append",
        default=[],
        help="Extra binary noul check as 'key=instruction' (repeatable; used with --topic)",
    )
    parser.add_argument("--questions", "-q", help="Custom JSON file mapping question_id -> Decisions API question spec")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Decisions model (default: {DEFAULT_MODEL})")
    parser.add_argument("--workers", type=int, default=6, help="Parallel worker threads (default: 6)")
    parser.add_argument("--limit", type=int, default=0, help="Screen only first N records (0 = all)")
    parser.add_argument("--include-prob", type=float, default=0.85, help="Min noul probability for AUTO-INCLUDE (default: 0.85)")
    parser.add_argument("--exclude-prob", type=float, default=0.15, help="Max noul probability for AUTO-EXCLUDE (default: 0.15)")
    parser.add_argument("--min-confidence", type=float, default=0.70, help="Min confidence for AUTO-EXCLUDE (default: 0.70)")
    parser.add_argument("--include-score", type=float, default=2.2, help="Min relevance score for AUTO-INCLUDE (default: 2.2)")
    parser.add_argument("--exclude-score", type=float, default=1.5, help="Max relevance score for AUTO-EXCLUDE (default: 1.5)")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds (default: 30)")
    parser.add_argument("--out-json", help="Write full screened JSON to file instead of stdout")
    parser.add_argument("--out-csv", help="Also export a flat screening table CSV")
    parser.add_argument("--summary", action="store_true", help="Print a concise screening summary table to stderr")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.stderr.write("Error: GEMINI_API_KEY environment variable is not set.\n")
        return 2

    if args.questions:
        q_data = load_json_auto(args.questions)
        questions = q_data.get("questions", q_data) if isinstance(q_data, dict) else {}
    elif args.topic:
        questions = build_default_questions(args.topic, args.criterion)
    else:
        sys.stderr.write("Error: provide either --topic or --questions <path.json>.\n")
        return 2

    records = extract_records(load_json_auto(args.input))
    if args.limit and args.limit > 0:
        records = records[: args.limit]

    if not records:
        sys.stderr.write("No records found to screen.\n")
        return 0

    screened: List[Optional[Dict[str, Any]]] = [None] * len(records)
    t_wall = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(screen_one, i + 1, rec, questions, api_key, args): i
            for i, rec in enumerate(records)
        }
        for fut in concurrent.futures.as_completed(futures):
            idx = futures[fut]
            screened[idx] = fut.result()

    wall_s = time.perf_counter() - t_wall
    results = [r for r in screened if r is not None]
    counts = {"AUTO-INCLUDE": 0, "HUMAN-REVIEW": 0, "AUTO-EXCLUDE": 0}
    for r in results:
        counts[r["route"]] = counts.get(r["route"], 0) + 1

    total_in = sum(r["input_tokens"] for r in results)
    total_out = sum(r["output_tokens"] for r in results)
    avg_ms = round(sum(r["latency_ms"] for r in results) / len(results))
    est_cost = total_in / 1_000_000.0 * PRICE_PER_1M_INPUT_TOKENS
    missing_abs_review = sum(1 for r in results if r["route"] == "HUMAN-REVIEW" and not r["has_abstract"])

    output_obj = {
        "model": args.model,
        "summary": {
            "total_screened": len(results),
            "routes": counts,
            "human_review_missing_abstract": missing_abs_review,
            "total_input_tokens": total_in,
            "total_output_tokens": total_out,
            "avg_latency_ms": avg_ms,
            "wall_time_s": round(wall_s, 2),
            "estimated_cost_usd": round(est_cost, 6),
        },
        "questions": questions,
        "results": results,
    }

    if args.out_csv:
        write_csv(args.out_csv, results, questions)

    if args.out_json:
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(output_obj, f, indent=2, ensure_ascii=False)
    else:
        sys.stdout.write(json.dumps(output_obj, indent=2, ensure_ascii=False) + "\n")

    if args.summary:
        sys.stderr.write(
            f"\nScreened {len(results)} papers in {wall_s:.2f}s (avg {avg_ms} ms/paper, "
            f"{total_in} in / {total_out} out tokens, est. ${est_cost:.5f})\n"
            f"Routes: AUTO-INCLUDE={counts['AUTO-INCLUDE']} | "
            f"HUMAN-REVIEW={counts['HUMAN-REVIEW']} (missing abstract: {missing_abs_review}) | "
            f"AUTO-EXCLUDE={counts['AUTO-EXCLUDE']}\n"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

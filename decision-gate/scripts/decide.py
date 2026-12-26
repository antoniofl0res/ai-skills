#!/usr/bin/env python3
"""
Zero-dependency Gemini Decision 2 batch triage and classification CLI/module.
Calls POST https://generativelanguage.googleapis.com/v1beta/decisions directly
using only the Python standard library (0 output tokens, calibrated probabilities).
"""

import argparse
import base64
import concurrent.futures
import csv
import glob
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

API_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
DEFAULT_MODEL = "gemini-decision-2"
PRICE_PER_1M_INPUT_TOKENS = 0.10
INLINE_BYTES_CAP = 14 * 1024 * 1024  # 14 MB safe cap before base64 expansion

RUBRICS_DIR = Path(__file__).resolve().parent.parent / "references" / "rubrics"

DEFAULT_RECORD_KEYS = (
    "Emails",
    "emails",
    "results",
    "items",
    "papers",
    "records",
    "trials",
)

EXT_MEDIA_MAP: Dict[str, Tuple[str, str]] = {
    ".pdf": ("document", "application/pdf"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".webp": ("image", "image/webp"),
    ".gif": ("image", "image/gif"),
    ".mp3": ("audio", "audio/mp3"),
    ".wav": ("audio", "audio/wav"),
    ".m4a": ("audio", "audio/mp4"),
    ".ogg": ("audio", "audio/ogg"),
    ".flac": ("audio", "audio/flac"),
    ".mp4": ("video", "video/mp4"),
    ".webm": ("video", "video/webm"),
    ".mov": ("video", "video/quicktime"),
}

IMAGE_RESOLUTIONS = {"low", "medium", "high", "ultra_high"}
DOC_VIDEO_RESOLUTIONS = {"low", "medium", "high"}


def load_json_auto(path: str) -> Any:
    """Load JSON handling stdin ('-'), UTF-16 LE/BE, UTF-8 with BOM, and UTF-8."""
    if path == "-":
        raw = sys.stdin.buffer.read()
    else:
        with open(path, "rb") as f:
            raw = f.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig")
    return json.loads(text)


def extract_records(data: Any, records_key: Optional[str] = None) -> List[Dict[str, Any]]:
    """Extract a list of dict records from a parsed JSON structure."""
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        if records_key:
            val = data.get(records_key)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
            raise ValueError(f"Key '{records_key}' not found or not a list in input JSON.")
        for key in DEFAULT_RECORD_KEYS:
            val = data.get(key)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
    raise ValueError(
        "Could not locate a list of records in input JSON. "
        "Pass --records-key to specify the array field name."
    )


def _decode_bytes_auto(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def load_records(path: str, records_key: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load records from .json, .jsonl/.ndjson, .csv, or stdin ('-')."""
    if path == "-":
        text = _decode_bytes_auto(sys.stdin.buffer.read()).strip()
        if not text:
            return []
        try:
            data = json.loads(text)
            return extract_records(data, records_key=records_key)
        except json.JSONDecodeError:
            records = []
            for line in text.splitlines():
                line = line.strip()
                if line:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        records.append(obj)
            return records

    ext = Path(path).suffix.lower()
    if ext in (".jsonl", ".ndjson"):
        with open(path, "rb") as f:
            text = _decode_bytes_auto(f.read())
        records = []
        for line in text.splitlines():
            line = line.strip()
            if line:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    records.append(obj)
        return records

    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    data = load_json_auto(path)
    return extract_records(data, records_key=records_key)


def build_media_block(file_path: str, resolution: str = "medium") -> Dict[str, Any]:
    """Build a Decisions API multimodal input block with resolution guardrails."""
    p = Path(file_path)
    if not p.is_file():
        raise FileNotFoundError(f"Media file not found: {file_path}")

    size = p.stat().st_size
    if size > INLINE_BYTES_CAP:
        raise ValueError(
            f"File exceeds inline cap ({size / (1024 * 1024):.1f} MB > "
            f"{INLINE_BYTES_CAP // (1024 * 1024)} MB): {file_path}"
        )

    ext = p.suffix.lower()
    if ext in EXT_MEDIA_MAP:
        block_type, mime_type = EXT_MEDIA_MAP[ext]
    else:
        guessed, _ = mimetypes.guess_type(str(p))
        if not guessed:
            raise ValueError(f"Unsupported or unknown media extension '{ext}': {file_path}")
        mime_type = guessed
        if mime_type == "application/pdf":
            block_type = "document"
        elif mime_type.startswith("image/"):
            block_type = "image"
        elif mime_type.startswith("audio/"):
            block_type = "audio"
        elif mime_type.startswith("video/"):
            block_type = "video"
        else:
            raise ValueError(f"Unsupported MIME type '{mime_type}' for Decisions API: {file_path}")

    data_b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    block: Dict[str, Any] = {
        "type": block_type,
        "mime_type": mime_type,
        "data": data_b64,
    }

    res = (resolution or "medium").lower()
    if block_type == "image":
        if res not in IMAGE_RESOLUTIONS:
            raise ValueError(f"Invalid image resolution '{res}'. Expected one of {sorted(IMAGE_RESOLUTIONS)}.")
        block["resolution"] = res
    elif block_type in ("document", "video"):
        if res == "ultra_high":
            sys.stderr.write(
                f"Warning: resolution='ultra_high' is image-only; clamping to 'high' for {block_type} '{p.name}'.\n"
            )
            res = "high"
        if res not in DOC_VIDEO_RESOLUTIONS:
            raise ValueError(
                f"Invalid {block_type} resolution '{res}'. Expected one of {sorted(DOC_VIDEO_RESOLUTIONS)}."
            )
        block["resolution"] = res
    # audio blocks must NOT include a resolution field

    return block


def call_decisions_api(
    input_payload: Union[str, List[Dict[str, Any]]],
    questions: Dict[str, Any],
    api_key: str,
    model: str = DEFAULT_MODEL,
    timeout: int = 45,
    max_retries: int = 3,
) -> Tuple[Dict[str, Any], float]:
    """Call POST /v1beta/decisions with exponential backoff on transient failures."""
    payload = json.dumps(
        {
            "model": model,
            "input": input_payload,
            "questions": questions,
        }
    ).encode("utf-8")

    last_err: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            API_URL,
            data=payload,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return body, (time.perf_counter() - t0) * 1000.0
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            last_err = RuntimeError(f"HTTP {e.code}: {err_body}")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise last_err from e
        except urllib.error.URLError as e:
            last_err = RuntimeError(f"Network error: {e}")
            if attempt < max_retries:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise last_err from e
    raise last_err or RuntimeError("Decisions API call failed")


def route_answers(
    answers: Dict[str, Any],
    routing: Optional[Dict[str, Any]] = None,
) -> str:
    """Route structured Decisions API answers into accept / review / reject labels."""
    cfg = routing or {}
    labels = cfg.get("labels") or {}
    accept_label = labels.get("accept", "AUTO-ACCEPT")
    review_label = labels.get("review", "HUMAN-REVIEW")
    reject_label = labels.get("reject", "AUTO-REJECT")

    include_prob = float(cfg.get("include_prob", 0.85))
    exclude_prob = float(cfg.get("exclude_prob", 0.15))
    min_confidence = float(cfg.get("min_confidence", 0.70))
    include_score = cfg.get("include_score", 2.2)
    exclude_score = cfg.get("exclude_score", 1.5)

    # Select noul answers for accept / reject gating (None = all noul answers, [] = none)
    all_noul = {
        k: v for k, v in answers.items() if isinstance(v, dict) and v.get("type") == "noul"
    }
    accept_keys = cfg.get("accept_noul_keys")
    reject_keys = cfg.get("reject_noul_keys")

    accept_noul = (
        [all_noul[k] for k in accept_keys if k in all_noul]
        if accept_keys is not None
        else list(all_noul.values())
    )
    reject_noul = (
        [all_noul[k] for k in reject_keys if k in all_noul]
        if reject_keys is not None
        else list(all_noul.values())
    )

    score_key = cfg.get("score_key")
    score_item = None
    if score_key and isinstance(answers.get(score_key), dict) and answers[score_key].get("type") == "score":
        score_item = answers[score_key]
    elif score_key is None:
        cand = answers.get("relevance")
        if isinstance(cand, dict) and cand.get("type") == "score":
            score_item = cand
        else:
            score_items = [v for v in answers.values() if isinstance(v, dict) and v.get("type") == "score"]
            score_item = score_items[0] if score_items else None

    score_val = score_item.get("score") if score_item else None

    # Accept gate
    noul_include_ok = all(item.get("noul", 0.0) >= include_prob for item in accept_noul) if accept_noul else True
    score_include_ok = (
        (score_val >= float(include_score)) if (score_val is not None and include_score is not None) else True
    )
    has_accept_signal = bool(accept_noul or (score_item is not None and include_score is not None))
    if has_accept_signal and noul_include_ok and score_include_ok:
        urgent = cfg.get("urgent_rule")
        if isinstance(urgent, dict):
            ukey = urgent.get("noul_key")
            umin = urgent.get("noul_min")
            smin = urgent.get("score_min")
            u_hit = False
            if ukey and umin is not None and isinstance(answers.get(ukey), dict):
                if answers[ukey].get("noul", 0.0) >= float(umin):
                    u_hit = True
            if smin is not None and score_val is not None and score_val >= float(smin):
                u_hit = True
            if u_hit:
                return str(urgent.get("label", "URGENT-ACTION"))
        return accept_label

    # Reject gate
    noul_exclude = any(
        item.get("noul", 1.0) <= exclude_prob and item.get("confidence", 0.0) >= min_confidence
        for item in reject_noul
    )
    score_exclude = (
        score_val is not None
        and exclude_score is not None
        and score_val < float(exclude_score)
        and score_item.get("confidence", 0.0) >= min_confidence
    )
    if noul_exclude and (score_val is None or exclude_score is None or score_val < float(exclude_score)):
        return reject_label
    if not reject_noul and score_exclude:
        return reject_label

    return review_label


def list_presets() -> Dict[str, Path]:
    if not RUBRICS_DIR.is_dir():
        return {}
    return {p.stem: p for p in sorted(RUBRICS_DIR.glob("*.json"))}


def load_rubric(
    preset: Optional[str] = None,
    questions_path: Optional[str] = None,
    noul_specs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Load rubric spec from preset, custom JSON file, and/or repeatable --noul specs."""
    rubric: Dict[str, Any] = {}
    if preset:
        presets = list_presets()
        if preset not in presets:
            avail = ", ".join(sorted(presets)) or "(none)"
            raise ValueError(f"Unknown preset '{preset}'. Available presets: {avail}")
        rubric = load_json_auto(str(presets[preset]))
    elif questions_path:
        raw = load_json_auto(questions_path)
        if not isinstance(raw, dict):
            raise ValueError("Questions JSON must be an object.")
        if "questions" in raw and isinstance(raw["questions"], dict):
            rubric = dict(raw)
        else:
            rubric = {"questions": dict(raw)}

    questions = dict(rubric.get("questions") or {})
    for idx, spec in enumerate(noul_specs or [], 1):
        if "=" in spec:
            k, instr = spec.split("=", 1)
            key = k.strip()
            instr = instr.strip()
        else:
            key = f"check_{idx}"
            instr = spec.strip()
        if key and instr:
            questions[key] = {"type": "noul", "instructions": instr}

    if not questions:
        raise ValueError("Provide --preset <name>, --questions <file.json>, or at least one --noul 'key=instruction'.")

    rubric["questions"] = questions
    return rubric


def apply_routing_overrides(base_routing: Optional[Dict[str, Any]], args: argparse.Namespace) -> Dict[str, Any]:
    routing = dict(base_routing or {})
    for attr, key in (
        ("include_prob", "include_prob"),
        ("exclude_prob", "exclude_prob"),
        ("min_confidence", "min_confidence"),
        ("include_score", "include_score"),
        ("exclude_score", "exclude_score"),
    ):
        val = getattr(args, attr, None)
        if val is not None:
            routing[key] = val
    return routing


def format_record(
    rec: Dict[str, Any],
    fields: Optional[List[str]] = None,
    max_body_chars: int = 4000,
) -> str:
    keys = fields if fields else list(rec.keys())
    lines: List[str] = []
    for k in keys:
        if k not in rec:
            continue
        val = rec[k]
        if val is None or val == "":
            continue
        sval = str(val) if not isinstance(val, (dict, list)) else json.dumps(val, ensure_ascii=False)
        if k.lower() in ("body", "abstract", "text", "content", "description") and max_body_chars > 0:
            sval = sval[:max_body_chars]
        lines.append(f"{k}: {sval}")
    return "\n".join(lines)


def guess_id(rec: Dict[str, Any], id_field: Optional[str], idx: int) -> str:
    if id_field and rec.get(id_field) not in (None, ""):
        return str(rec[id_field])
    for k in ("record_id", "id", "pmid", "doi", "ConversationTopic", "path", "filename"):
        if rec.get(k) not in (None, ""):
            return str(rec[k])
    return str(idx)


def guess_title(rec: Dict[str, Any]) -> str:
    for k in ("title", "Title", "subject", "Subject", "filename", "name", "Name"):
        if rec.get(k):
            return str(rec[k]).replace("\n", " ").strip()
    return ""


def flatten_csv_rows(results: List[Dict[str, Any]], questions: Dict[str, Any]) -> Tuple[List[str], List[Dict[str, Any]]]:
    q_keys = list(questions.keys())
    fieldnames = ["index", "id", "route", "title_or_subject"]
    for k in q_keys:
        qtype = questions[k].get("type")
        if qtype == "noul":
            fieldnames.extend([f"{k}_p", f"{k}_conf"])
        elif qtype == "choice":
            fieldnames.extend([f"{k}_choice", f"{k}_conf"])
        elif qtype == "score":
            fieldnames.extend([f"{k}_score", f"{k}_conf"])
    fieldnames.extend(["input_tokens", "latency_ms"])

    rows: List[Dict[str, Any]] = []
    for item in results:
        row: Dict[str, Any] = {
            "index": item.get("index", ""),
            "id": item.get("id", ""),
            "route": item.get("route", ""),
            "title_or_subject": item.get("title_or_subject", ""),
            "input_tokens": item.get("input_tokens", 0),
            "latency_ms": item.get("latency_ms", 0),
        }
        ans = item.get("answers") or {}
        for k in q_keys:
            a = ans.get(k) or {}
            qtype = questions[k].get("type")
            if qtype == "noul":
                row[f"{k}_p"] = round(a["noul"], 4) if "noul" in a else ""
                row[f"{k}_conf"] = round(a["confidence"], 4) if "confidence" in a else ""
            elif qtype == "choice":
                row[f"{k}_choice"] = a.get("choice", "")
                row[f"{k}_conf"] = round(a["confidence"], 4) if "confidence" in a else ""
            elif qtype == "score":
                row[f"{k}_score"] = round(a["score"], 4) if "score" in a else ""
                row[f"{k}_conf"] = round(a["confidence"], 4) if "confidence" in a else ""
        rows.append(row)
    return fieldnames, rows


def write_outputs(
    output_obj: Dict[str, Any],
    results: List[Dict[str, Any]],
    questions: Dict[str, Any],
    out_json: Optional[str],
    out_csv: Optional[str],
    summary: bool,
    unit_label: str,
) -> None:
    if out_csv:
        fieldnames, rows = flatten_csv_rows(results, questions)
        Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    if out_json:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(output_obj, f, indent=2, ensure_ascii=False)
    else:
        sys.stdout.write(json.dumps(output_obj, indent=2, ensure_ascii=False) + "\n")

    if summary:
        s = output_obj["summary"]
        routes_str = " | ".join(f"{k}={v}" for k, v in sorted(s["routes"].items()))
        sys.stderr.write(
            f"\nScreened {s['total_screened']} {unit_label} in {s['wall_time_s']:.2f}s "
            f"(avg {s['avg_latency_ms']} ms/item, {s['total_input_tokens']} in / "
            f"{s['total_output_tokens']} out tokens, est. ${s['estimated_cost_usd']:.6f})\n"
            f"Routes: {routes_str}\n"
        )


def summarize_results(results: List[Dict[str, Any]], wall_s: float) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for r in results:
        rt = r.get("route", "UNKNOWN")
        counts[rt] = counts.get(rt, 0) + 1
    total_in = sum(r.get("input_tokens", 0) for r in results)
    total_out = sum(r.get("output_tokens", 0) for r in results)
    billed = [r for r in results if not r.get("bypassed")]
    avg_ms = round(sum(r.get("latency_ms", 0) for r in billed) / len(billed)) if billed else 0
    est_cost = total_in / 1_000_000.0 * PRICE_PER_1M_INPUT_TOKENS
    return {
        "total_screened": len(results),
        "bypassed_count": len(results) - len(billed),
        "routes": counts,
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "avg_latency_ms": avg_ms,
        "wall_time_s": round(wall_s, 2),
        "estimated_cost_usd": round(est_cost, 6),
    }


def _require_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.stderr.write("Error: GEMINI_API_KEY environment variable is not set.\n")
        sys.exit(2)
    return key


def cmd_presets(_args: argparse.Namespace) -> int:
    presets = list_presets()
    if not presets:
        print(f"No presets found in {RUBRICS_DIR}")
        return 0
    for name, path in presets.items():
        data = load_json_auto(str(path))
        desc = data.get("description", "")
        q_summary = ", ".join(f"{k}:{v.get('type')}" for k, v in (data.get("questions") or {}).items())
        labels = (data.get("routing") or {}).get("labels") or {}
        label_str = " / ".join(
            [labels.get("accept", "AUTO-ACCEPT"), labels.get("review", "HUMAN-REVIEW"), labels.get("reject", "AUTO-REJECT")]
        )
        print(f"{name}")
        print(f"  description: {desc}")
        print(f"  questions:   {q_summary}")
        print(f"  routes:      {label_str}")
        if data.get("bypass_if"):
            bp = data["bypass_if"]
            print(f"  bypass_if:   {bp.get('field')} == {bp.get('equals')!r} -> {bp.get('route')}")
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    rubric = load_rubric(args.preset, args.questions, args.noul)
    questions = rubric["questions"]
    routing = apply_routing_overrides(rubric.get("routing"), args)
    bypass_if = rubric.get("bypass_if")

    records_key = args.records_key or rubric.get("records_key")
    fields = [f.strip() for f in args.fields.split(",") if f.strip()] if args.fields else rubric.get("format_fields")

    records = load_records(args.input, records_key=records_key)
    if args.limit and args.limit > 0:
        records = records[: args.limit]

    if args.dry_run:
        sample = format_record(records[0], fields=fields, max_body_chars=args.max_body_chars) if records else ""
        preview = {
            "dry_run": True,
            "model": args.model,
            "record_count": len(records),
            "questions": list(questions.keys()),
            "routing": routing,
            "bypass_if": bypass_if,
            "first_payload_preview": sample,
        }
        sys.stdout.write(json.dumps(preview, indent=2, ensure_ascii=False) + "\n")
        return 0

    if not records:
        sys.stderr.write("No records found to screen.\n")
        return 0

    api_key = _require_api_key()
    results: List[Optional[Dict[str, Any]]] = [None] * len(records)

    def _run_one(i: int, rec: Dict[str, Any]) -> Dict[str, Any]:
        rec_id = guess_id(rec, args.id_field, i + 1)
        title = guess_title(rec)
        if isinstance(bypass_if, dict):
            bfield = bypass_if.get("field")
            bequals = bypass_if.get("equals")
            if bfield and str(rec.get(bfield, "")) == str(bequals):
                return {
                    "index": i + 1,
                    "id": rec_id,
                    "title_or_subject": title,
                    "route": str(bypass_if.get("route", "BYPASS")),
                    "bypassed": True,
                    "answers": {},
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "latency_ms": 0,
                }

        text = format_record(rec, fields=fields, max_body_chars=args.max_body_chars)
        resp, dt_ms = call_decisions_api(
            text, questions, api_key=api_key, model=args.model, timeout=args.timeout
        )
        answers = resp.get("answers", {})
        usage = resp.get("usage", {})
        return {
            "index": i + 1,
            "id": rec_id,
            "title_or_subject": title,
            "route": route_answers(answers, routing),
            "bypassed": False,
            "answers": answers,
            "input_tokens": usage.get("total_input_tokens", 0),
            "output_tokens": usage.get("total_output_tokens", 0),
            "latency_ms": round(dt_ms),
        }

    t_wall = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(_run_one, i, rec): i for i, rec in enumerate(records)}
        for fut in concurrent.futures.as_completed(futs):
            results[futs[fut]] = fut.result()
    wall_s = time.perf_counter() - t_wall

    final_results = [r for r in results if r is not None]
    output_obj = {
        "model": args.model,
        "summary": summarize_results(final_results, wall_s),
        "questions": questions,
        "results": final_results,
    }
    write_outputs(output_obj, final_results, questions, args.out_json, args.out_csv, args.summary, "items")
    return 0


def _collect_files(paths: List[str], pattern: str, recursive: bool) -> List[Path]:
    collected: List[Path] = []
    seen = set()
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                collected.append(rp)
        elif p.is_dir():
            iterator = p.rglob(pattern) if recursive else p.glob(pattern)
            for item in sorted(iterator):
                if item.is_file():
                    rp = item.resolve()
                    if rp not in seen:
                        seen.add(rp)
                        collected.append(rp)
        else:
            for m in sorted(glob.glob(raw, recursive=recursive)):
                mp = Path(m)
                if mp.is_file():
                    rp = mp.resolve()
                    if rp not in seen:
                        seen.add(rp)
                        collected.append(rp)
    return collected


def cmd_files(args: argparse.Namespace) -> int:
    rubric = load_rubric(args.preset, args.questions, args.noul)
    questions = rubric["questions"]
    routing = apply_routing_overrides(rubric.get("routing"), args)

    files = _collect_files(args.paths, args.glob, args.recursive)
    if args.limit and args.limit > 0:
        files = files[: args.limit]

    if args.dry_run:
        preview = {
            "dry_run": True,
            "model": args.model,
            "file_count": len(files),
            "resolution": args.resolution,
            "files": [str(f) for f in files[:20]],
            "questions": list(questions.keys()),
            "routing": routing,
        }
        sys.stdout.write(json.dumps(preview, indent=2, ensure_ascii=False) + "\n")
        return 0

    if not files:
        sys.stderr.write("No matching files found.\n")
        return 0

    api_key = _require_api_key()
    results: List[Optional[Dict[str, Any]]] = [None] * len(files)

    def _run_file(i: int, fpath: Path) -> Dict[str, Any]:
        media_block = build_media_block(str(fpath), resolution=args.resolution)
        payload_input: List[Dict[str, Any]] = []
        if args.context:
            payload_input.append({"type": "text", "text": args.context})
        payload_input.append(media_block)

        resp, dt_ms = call_decisions_api(
            payload_input, questions, api_key=api_key, model=args.model, timeout=args.timeout
        )
        answers = resp.get("answers", {})
        usage = resp.get("usage", {})
        return {
            "index": i + 1,
            "id": fpath.name,
            "title_or_subject": fpath.name,
            "path": str(fpath),
            "route": route_answers(answers, routing),
            "bypassed": False,
            "answers": answers,
            "input_tokens": usage.get("total_input_tokens", 0),
            "output_tokens": usage.get("total_output_tokens", 0),
            "latency_ms": round(dt_ms),
        }

    t_wall = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(_run_file, i, fp): i for i, fp in enumerate(files)}
        for fut in concurrent.futures.as_completed(futs):
            results[futs[fut]] = fut.result()
    wall_s = time.perf_counter() - t_wall

    final_results = [r for r in results if r is not None]
    output_obj = {
        "model": args.model,
        "resolution": args.resolution,
        "summary": summarize_results(final_results, wall_s),
        "questions": questions,
        "results": final_results,
    }
    write_outputs(output_obj, final_results, questions, args.out_json, args.out_csv, args.summary, "files")
    return 0


def cmd_one(args: argparse.Namespace) -> int:
    rubric = load_rubric(args.preset, args.questions, args.noul)
    questions = rubric["questions"]
    routing = apply_routing_overrides(rubric.get("routing"), args)

    text = None
    if args.text is not None:
        text = args.text
    elif args.stdin:
        text = _decode_bytes_auto(sys.stdin.buffer.read())

    if args.file:
        blocks: List[Dict[str, Any]] = []
        if text:
            blocks.append({"type": "text", "text": text})
        blocks.append(build_media_block(args.file, resolution=args.resolution))
        input_payload: Union[str, List[Dict[str, Any]]] = blocks
    elif text is not None:
        input_payload = text
    else:
        raise ValueError("Provide --text, --stdin, or --file for 'one'.")

    api_key = _require_api_key()
    resp, dt_ms = call_decisions_api(
        input_payload, questions, api_key=api_key, model=args.model, timeout=args.timeout
    )
    answers = resp.get("answers", {})
    usage = resp.get("usage", {})
    out = {
        "model": args.model,
        "route": route_answers(answers, routing),
        "answers": answers,
        "usage": usage,
        "latency_ms": round(dt_ms),
        "estimated_cost_usd": round(usage.get("total_input_tokens", 0) / 1_000_000.0 * PRICE_PER_1M_INPUT_TOKENS, 6),
    }
    sys.stdout.write(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return 0


def _add_rubric_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--preset", help="Preset rubric name from references/rubrics/ (see 'presets')")
    p.add_argument("--questions", "-q", help="Custom rubric JSON file")
    p.add_argument("--noul", action="append", default=[], help="Add binary noul question as 'key=instruction' (repeatable)")
    p.add_argument("--model", default=DEFAULT_MODEL, help=f"Decisions model (default: {DEFAULT_MODEL})")
    p.add_argument("--include-prob", type=float, default=None, help="Override min noul probability for accept")
    p.add_argument("--exclude-prob", type=float, default=None, help="Override max noul probability for reject")
    p.add_argument("--min-confidence", type=float, default=None, help="Override min confidence for reject")
    p.add_argument("--include-score", type=float, default=None, help="Override min score for accept")
    p.add_argument("--exclude-score", type=float, default=None, help="Override max score for reject")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Zero-dependency Gemini Decision 2 batch triage and classification CLI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pre = sub.add_parser("presets", help="List bundled rubric presets.")
    p_pre.set_defaults(func=cmd_presets)

    p_batch = sub.add_parser("batch", help="Screen .json, .jsonl, .csv, or stdin records in parallel.")
    p_batch.add_argument("--input", "-i", required=True, help="Input file (.json/.jsonl/.csv) or '-' for stdin")
    _add_rubric_args(p_batch)
    p_batch.add_argument("--records-key", help="JSON array key holding records (overrides preset)")
    p_batch.add_argument("--fields", help="Comma-separated record fields to include in prompt")
    p_batch.add_argument("--id-field", help="Record field to use as item id")
    p_batch.add_argument("--max-body-chars", type=int, default=4000, help="Truncate body/abstract fields (default: 4000)")
    p_batch.add_argument("--workers", type=int, default=6, help="Parallel worker threads (default: 6)")
    p_batch.add_argument("--limit", type=int, default=0, help="Process only first N records (0 = all)")
    p_batch.add_argument("--timeout", type=int, default=45, help="HTTP timeout in seconds (default: 45)")
    p_batch.add_argument("--out-json", help="Write full JSON output to file instead of stdout")
    p_batch.add_argument("--out-csv", help="Also write flat CSV output")
    p_batch.add_argument("--summary", action="store_true", help="Print summary line to stderr")
    p_batch.add_argument("--dry-run", action="store_true", help="Validate input and rubric without calling the API")
    p_batch.set_defaults(func=cmd_batch)

    p_files = sub.add_parser("files", help="Screen local PDFs, images, audio, or video files in parallel.")
    p_files.add_argument("paths", nargs="+", help="Files, directories, or glob patterns")
    _add_rubric_args(p_files)
    p_files.add_argument("--glob", default="*.pdf", help="Filename glob when scanning directories (default: *.pdf)")
    p_files.add_argument("--recursive", action="store_true", help="Recurse into subdirectories")
    p_files.add_argument(
        "--resolution",
        default="medium",
        choices=["low", "medium", "high", "ultra_high"],
        help="Media resolution (ultra_high is image-only; auto-clamped to high for PDFs/video)",
    )
    p_files.add_argument("--context", help="Optional text instruction block prepended before each file")
    p_files.add_argument("--workers", type=int, default=4, help="Parallel worker threads (default: 4)")
    p_files.add_argument("--limit", type=int, default=0, help="Process only first N files (0 = all)")
    p_files.add_argument("--timeout", type=int, default=60, help="HTTP timeout in seconds (default: 60)")
    p_files.add_argument("--out-json", help="Write full JSON output to file instead of stdout")
    p_files.add_argument("--out-csv", help="Also write flat CSV output")
    p_files.add_argument("--summary", action="store_true", help="Print summary line to stderr")
    p_files.add_argument("--dry-run", action="store_true", help="List matched files and rubric without calling the API")
    p_files.set_defaults(func=cmd_files)

    p_one = sub.add_parser("one", help="Evaluate a single text snippet or media file.")
    _add_rubric_args(p_one)
    p_one.add_argument("--text", help="Inline text input")
    p_one.add_argument("--stdin", action="store_true", help="Read text input from stdin")
    p_one.add_argument("--file", help="Path to a local PDF, image, audio, or video file")
    p_one.add_argument(
        "--resolution",
        default="medium",
        choices=["low", "medium", "high", "ultra_high"],
        help="Media resolution for --file (default: medium)",
    )
    p_one.add_argument("--timeout", type=int, default=60, help="HTTP timeout in seconds (default: 60)")
    p_one.set_defaults(func=cmd_one)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Deterministic PRISMA 2020 flow diagram validator and SVG generator.

Validates two-column PRISMA 2020 arithmetic invariants (databases/registers vs
other methods) and emits a clean, non-overlapping SVG styled in the
my-professional-style palette (#C8102E, #2B2B2B, #F2F2F2, #FFFFFF).

Usage:
    python scripts/prisma_flow.py --template
    python scripts/prisma_flow.py --counts counts.json --out prisma_flow.svg
    python scripts/prisma_flow.py --counts counts.json --check-only
    python scripts/prisma_flow.py --counts counts.json --out prisma_flow_audit.svg --allow-discrepancies
"""

import argparse
import html
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TEMPLATE = {
    "title": "PRISMA 2020 Flow Diagram of Study Selection",
    "subtitle": "Search date: YYYY-MM-DD | Review type: Systematic review",
    "databases": [
        {"name": "PubMed", "count": 0},
        {"name": "Europe PMC", "count": 0},
        {"name": "OpenAlex", "count": 0},
    ],
    "registers": [],
    "removed_before_screening": {
        "duplicates": 0,
        "automation_ineligible": 0,
        "other_reasons": 0,
        "deferred_by_cap": 0,
    },
    "records_screened": 0,
    "records_excluded_ta": 0,
    "ta_exclusion_breakdown": [],
    "reports_sought_db": 0,
    "reports_not_retrieved_db": 0,
    "reports_assessed_db": 0,
    "reports_excluded_db_reasons": [
        {"code": "A", "label": "Wrong population", "count": 0},
    ],
    "other_methods": {
        "enabled": False,
        "sources": [],
        "reports_sought": 0,
        "reports_not_retrieved": 0,
        "reports_assessed": 0,
        "reports_excluded_reasons": [],
    },
    "included": {
        "studies_included": 0,
        "reports_included": 0,
        "studies_meta_analysis": None,
        "note": "",
    },
    "footer_note": "Adapted from Page MJ et al. (2021) PRISMA 2020 statement, BMJ 372:n71.",
}


def validate_counts(data: dict) -> list[str]:
    """Return list of arithmetic/structural discrepancies (empty if valid)."""
    issues: list[str] = []

    db_total = sum(int(d.get("count", 0)) for d in data.get("databases", []))
    reg_total = sum(int(r.get("count", 0)) for r in data.get("registers", []))
    ident_db_reg = db_total + reg_total

    rem = data.get("removed_before_screening", {})
    rem_total = (
        int(rem.get("duplicates", 0))
        + int(rem.get("automation_ineligible", 0))
        + int(rem.get("other_reasons", 0))
        + int(rem.get("deferred_by_cap", 0))
    )

    screened = int(data.get("records_screened", 0))
    expected_screened = ident_db_reg - rem_total
    if screened != expected_screened:
        issues.append(
            f"D1 (Identification -> Screening): Databases+Registers ({ident_db_reg}) "
            f"- Removed before screening ({rem_total}) = {expected_screened}, "
            f"but records_screened = {screened} (delta {screened - expected_screened:+d})."
        )

    excl_ta = int(data.get("records_excluded_ta", 0))
    ta_breakdown = data.get("ta_exclusion_breakdown", [])
    if ta_breakdown:
        ta_sum = sum(int(x.get("count", 0)) for x in ta_breakdown)
        if ta_sum != excl_ta:
            issues.append(
                f"T/A breakdown mismatch: sum of ta_exclusion_breakdown ({ta_sum}) "
                f"!= records_excluded_ta ({excl_ta})."
            )

    sought_db = int(data.get("reports_sought_db", 0))
    expected_sought_db = screened - excl_ta
    if sought_db != expected_sought_db:
        issues.append(
            f"D2 (Screening -> Retrieval): records_screened ({screened}) "
            f"- records_excluded_ta ({excl_ta}) = {expected_sought_db}, "
            f"but reports_sought_db = {sought_db} (delta {sought_db - expected_sought_db:+d})."
        )

    not_ret_db = int(data.get("reports_not_retrieved_db", 0))
    assessed_db = int(data.get("reports_assessed_db", 0))
    expected_assessed_db = sought_db - not_ret_db
    if assessed_db != expected_assessed_db:
        issues.append(
            f"Retrieval -> Eligibility mismatch: reports_sought_db ({sought_db}) "
            f"- reports_not_retrieved_db ({not_ret_db}) = {expected_assessed_db}, "
            f"but reports_assessed_db = {assessed_db}."
        )

    ft_reasons_db = data.get("reports_excluded_db_reasons", [])
    excl_db_sum = sum(int(r.get("count", 0)) for r in ft_reasons_db)
    if "reports_excluded_db_total" in data:
        declared_excl_db = int(data["reports_excluded_db_total"])
        if declared_excl_db != excl_db_sum:
            issues.append(
                f"D3 (Full-text exclusion reasons): declared reports_excluded_db_total ({declared_excl_db}) "
                f"!= sum of itemized reasons ({excl_db_sum}, delta {excl_db_sum - declared_excl_db:+d})."
            )
        excl_db_effective = declared_excl_db
    else:
        excl_db_effective = excl_db_sum

    remaining_db = assessed_db - excl_db_effective

    other = data.get("other_methods", {})
    other_enabled = bool(other.get("enabled", False)) or bool(other.get("sources"))
    remaining_other = 0
    if other_enabled:
        other_ident = sum(int(s.get("count", 0)) for s in other.get("sources", []))
        other_sought = int(other.get("reports_sought", 0))
        if other_ident and other_sought != other_ident:
            issues.append(
                f"Other-methods identification ({other_ident}) != reports_sought ({other_sought})."
            )
        other_not_ret = int(other.get("reports_not_retrieved", 0))
        other_assessed = int(other.get("reports_assessed", 0))
        if other_assessed != other_sought - other_not_ret:
            issues.append(
                f"Other-methods sought ({other_sought}) - not_retrieved ({other_not_ret}) "
                f"!= assessed ({other_assessed})."
            )
        other_excl_sum = sum(int(r.get("count", 0)) for r in other.get("reports_excluded_reasons", []))
        if "reports_excluded_total" in other:
            decl_o = int(other["reports_excluded_total"])
            if decl_o != other_excl_sum:
                issues.append(
                    f"Other-methods excluded total ({decl_o}) != itemized sum ({other_excl_sum})."
                )
            remaining_other = other_assessed - decl_o
        else:
            remaining_other = other_assessed - other_excl_sum

    inc = data.get("included", {})
    studies_inc = int(inc.get("studies_included", 0))
    reports_inc = int(inc.get("reports_included", studies_inc))
    expected_reports = remaining_db + remaining_other
    if reports_inc != expected_reports:
        issues.append(
            f"Included reports mismatch: assessed minus excluded across tracks = {expected_reports}, "
            f"but reports_included = {reports_inc}."
        )
    if studies_inc > reports_inc and reports_inc > 0:
        issues.append(
            f"studies_included ({studies_inc}) cannot exceed reports_included ({reports_inc})."
        )
    ma_n = inc.get("studies_meta_analysis")
    if ma_n is not None and int(ma_n) > studies_inc:
        issues.append(
            f"studies_meta_analysis ({ma_n}) cannot exceed studies_included ({studies_inc})."
        )

    return issues


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _wrap_lines(lines: list[str], max_chars: int = 44) -> list[str]:
    out: list[str] = []
    for line in lines:
        if len(line) <= max_chars:
            out.append(line)
            continue
        words = line.split(" ")
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if len(cand) <= max_chars:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                cur = w
        if cur:
            out.append(cur)
    return out


def _box(
    x: int,
    y: int,
    w: int,
    h: int,
    heading: str,
    body_lines: list[str],
    fill: str = "#F2F2F2",
    stroke: str = "#C8102E",
    stroke_w: float = 1.6,
    header_fill: str | None = None,
) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" ry="6" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
    ]
    text_y = y + 20
    if header_fill:
        parts.append(
            f'<path d="M{x+6},{y} h{w-12} a6,6 0 0 1 6,6 v22 h-{w} v-22 a6,6 0 0 1 6,-6 z" '
            f'fill="{header_fill}"/>'
        )
        parts.append(
            f'<text x="{x + 12}" y="{y + 19}" font-family="Helvetica Neue, Arial, sans-serif" '
            f'font-size="12" font-weight="700" fill="#FFFFFF">{_esc(heading)}</text>'
        )
        text_y = y + 44
    else:
        parts.append(
            f'<text x="{x + 12}" y="{text_y}" font-family="Helvetica Neue, Arial, sans-serif" '
            f'font-size="12" font-weight="700" fill="#2B2B2B">{_esc(heading)}</text>'
        )
        text_y += 18

    for line in body_lines:
        parts.append(
            f'<text x="{x + 12}" y="{text_y}" font-family="Helvetica Neue, Arial, sans-serif" '
            f'font-size="11" fill="#2B2B2B">{_esc(line)}</text>'
        )
        text_y += 15
    return "\n  ".join(parts)


def _arrow(x1: int, y1: int, x2: int, y2: int, color: str = "#C8102E") -> str:
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{color}" stroke-width="1.6" marker-end="url(#arrow)"/>'
    )


def render_svg(data: dict, issues: list[str]) -> str:
    other = data.get("other_methods", {})
    other_enabled = bool(other.get("enabled", False)) or bool(other.get("sources"))
    width = 1220 if other_enabled else 920

    # Prepare text blocks and compute dynamic box heights so nothing clips or overlaps
    db_lines = [f"• {d['name']}: n = {d['count']}" for d in data.get("databases", [])]
    reg_lines = [f"• {r['name']}: n = {r['count']}" for r in data.get("registers", [])]
    db_reg_sum = sum(int(d.get("count", 0)) for d in data.get("databases", [])) + sum(
        int(r.get("count", 0)) for r in data.get("registers", [])
    )
    ident_lines = _wrap_lines(
        [f"Databases (n = {sum(int(d.get('count',0)) for d in data.get('databases', []))}):"]
        + db_lines
        + ([f"Registers (n = {sum(int(r.get('count',0)) for r in data.get('registers', []))}):"] + reg_lines if reg_lines else [])
        + [f"Combined total: n = {db_reg_sum}"],
        max_chars=44,
    )

    rem = data.get("removed_before_screening", {})
    rem_lines_raw = [f"• Duplicates removed: n = {rem.get('duplicates', 0)}"]
    if int(rem.get("automation_ineligible", 0)):
        rem_lines_raw.append(f"• Ineligible (automation): n = {rem['automation_ineligible']}")
    if int(rem.get("other_reasons", 0)):
        rem_lines_raw.append(f"• Removed (other): n = {rem['other_reasons']}")
    if int(rem.get("deferred_by_cap", 0)):
        rem_lines_raw.append(f"• Deferred by screening cap: n = {rem['deferred_by_cap']}")
    rem_lines = _wrap_lines(rem_lines_raw, max_chars=44)

    h_row1 = max(92, 46 + 15 * max(len(ident_lines), len(rem_lines)))

    screened_lines = [f"n = {data.get('records_screened', 0)}"]
    ta_excl_lines = _wrap_lines(
        [f"Total excluded: n = {data.get('records_excluded_ta', 0)}"]
        + [f"• {x['label']}: n = {x['count']}" for x in data.get("ta_exclusion_breakdown", [])],
        max_chars=44,
    )
    h_row2 = max(78, 46 + 15 * max(len(screened_lines), len(ta_excl_lines)))

    sought_lines = [f"n = {data.get('reports_sought_db', 0)}"]
    not_ret_lines = [f"n = {data.get('reports_not_retrieved_db', 0)}"]
    h_row3 = max(70, 46 + 15 * max(len(sought_lines), len(not_ret_lines)))

    assessed_lines = [f"n = {data.get('reports_assessed_db', 0)}"]
    ft_reasons = data.get("reports_excluded_db_reasons", [])
    excl_db_tot = data.get("reports_excluded_db_total", sum(int(r.get("count", 0)) for r in ft_reasons))
    ft_excl_lines = _wrap_lines(
        [f"Total excluded: n = {excl_db_tot}"]
        + [f"• {r.get('code', '')}: {r['label']} (n = {r['count']})" for r in ft_reasons],
        max_chars=44,
    )
    h_row4 = max(86, 46 + 15 * max(len(assessed_lines), len(ft_excl_lines)))

    inc = data.get("included", {})
    inc_lines_raw = [
        f"• Studies included in review: n = {inc.get('studies_included', 0)}",
        f"• Reports of included studies: n = {inc.get('reports_included', inc.get('studies_included', 0))}",
    ]
    if inc.get("studies_meta_analysis") is not None:
        inc_lines_raw.append(f"• Studies in meta-analysis: n = {inc['studies_meta_analysis']}")
    if inc.get("note"):
        inc_lines_raw.append(inc["note"])
    inc_lines = _wrap_lines(inc_lines_raw, max_chars=48)
    h_row5 = max(84, 46 + 15 * len(inc_lines))

    # Y coordinates
    y_banner = 82
    y1 = y_banner + 38
    y2 = y1 + h_row1 + 28
    y3 = y2 + h_row2 + 28
    y4 = y3 + h_row3 + 28
    y5 = y4 + h_row4 + 32

    issue_lines = (
        _wrap_lines([f"• {iss}" for iss in issues], max_chars=110 if other_enabled else 84)
        if issues
        else []
    )
    alert_h = (34 + 15 * len(issue_lines)) if issue_lines else 0
    y_alert = y5 + h_row5 + 22
    footer_y = (y_alert + alert_h + 24) if issue_lines else (y5 + h_row5 + 32)
    height = footer_y + 20

    # Column X layout
    phase_x, phase_w = 18, 36
    c1_x, c1_w = 72, 370
    c2_x, c2_w = 482, 370
    c3_x, c3_w = 886, 310

    elems: list[str] = []
    # Title & subtitle
    elems.append(
        f'<text x="{width // 2}" y="32" text-anchor="middle" '
        f'font-family="Helvetica Neue, Arial, sans-serif" font-size="18" font-weight="700" fill="#2B2B2B">'
        f'{_esc(data.get("title", "PRISMA 2020 Flow Diagram"))}</text>'
    )
    elems.append(
        f'<text x="{width // 2}" y="54" text-anchor="middle" '
        f'font-family="Helvetica Neue, Arial, sans-serif" font-size="12" fill="#5A5A5A">'
        f'{_esc(data.get("subtitle", ""))}</text>'
    )

    # Column header banners
    elems.append(_box(c1_x, y_banner, c1_w + 40 + c2_w, 26, "Identification of studies via databases and registers", [], fill="#C8102E", stroke="#C8102E", header_fill="#C8102E"))
    if other_enabled:
        elems.append(_box(c3_x, y_banner, c3_w, 26, "Via other methods", [], fill="#2B2B2B", stroke="#2B2B2B", header_fill="#2B2B2B"))

    # Phase vertical sidebars
    phases = [
        ("IDENTIFICATION", y1, h_row1),
        ("SCREENING", y2, (y4 + h_row4) - y2),
        ("INCLUDED", y5, h_row5),
    ]
    for label, py, ph in phases:
        cy = py + ph // 2
        cx = phase_x + phase_w // 2
        elems.append(f'<rect x="{phase_x}" y="{py}" width="{phase_w}" height="{ph}" rx="5" fill="#C8102E"/>')
        elems.append(
            f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
            f'transform="rotate(-90 {cx} {cy})" font-family="Helvetica Neue, Arial, sans-serif" '
            f'font-size="11" font-weight="700" letter-spacing="1.2" fill="#FFFFFF">{label}</text>'
        )

    # Left + Middle boxes (Databases & Registers track)
    elems.append(_box(c1_x, y1, c1_w, h_row1, "Records identified from:", ident_lines))
    elems.append(_box(c2_x, y1, c2_w, h_row1, "Records removed before screening:", rem_lines, fill="#FFFFFF"))
    elems.append(_arrow(c1_x + c1_w, y1 + h_row1 // 2, c2_x - 2, y1 + h_row1 // 2))
    elems.append(_arrow(c1_x + c1_w // 2, y1 + h_row1, c1_x + c1_w // 2, y2 - 2))

    elems.append(_box(c1_x, y2, c1_w, h_row2, "Records screened (Title / Abstract)", screened_lines))
    elems.append(_box(c2_x, y2, c2_w, h_row2, "Records excluded", ta_excl_lines, fill="#FFFFFF"))
    elems.append(_arrow(c1_x + c1_w, y2 + h_row2 // 2, c2_x - 2, y2 + h_row2 // 2))
    elems.append(_arrow(c1_x + c1_w // 2, y2 + h_row2, c1_x + c1_w // 2, y3 - 2))

    elems.append(_box(c1_x, y3, c1_w, h_row3, "Reports sought for retrieval", sought_lines))
    elems.append(_box(c2_x, y3, c2_w, h_row3, "Reports not retrieved", not_ret_lines, fill="#FFFFFF"))
    elems.append(_arrow(c1_x + c1_w, y3 + h_row3 // 2, c2_x - 2, y3 + h_row3 // 2))
    elems.append(_arrow(c1_x + c1_w // 2, y3 + h_row3, c1_x + c1_w // 2, y4 - 2))

    elems.append(_box(c1_x, y4, c1_w, h_row4, "Reports assessed for eligibility", assessed_lines))
    elems.append(_box(c2_x, y4, c2_w, h_row4, "Reports excluded (with reasons)", ft_excl_lines, fill="#FFFFFF"))
    elems.append(_arrow(c1_x + c1_w, y4 + h_row4 // 2, c2_x - 2, y4 + h_row4 // 2))
    elems.append(_arrow(c1_x + c1_w // 2, y4 + h_row4, c1_x + c1_w // 2, y5 - 2))

    # Included box
    elems.append(_box(c1_x, y5, c1_w, h_row5, "Studies included in review", inc_lines, stroke_w=2.2))

    # Right column (Other methods)
    if other_enabled:
        o_src = _wrap_lines([f"• {s['name']}: n = {s['count']}" for s in other.get("sources", [])], max_chars=36)
        elems.append(_box(c3_x, y1, c3_w, h_row1, "Records from other methods:", o_src))
        elems.append(_arrow(c3_x + c3_w // 2, y1 + h_row1, c3_x + c3_w // 2, y3 - 2))

        elems.append(_box(c3_x, y3, c3_w, h_row3, "Reports sought (other methods)", [f"n = {other.get('reports_sought', 0)}", f"Not retrieved: n = {other.get('reports_not_retrieved', 0)}"]))
        elems.append(_arrow(c3_x + c3_w // 2, y3 + h_row3, c3_x + c3_w // 2, y4 - 2))

        o_excl = other.get("reports_excluded_reasons", [])
        o_excl_tot = other.get("reports_excluded_total", sum(int(r.get("count", 0)) for r in o_excl))
        o_ass_lines = _wrap_lines(
            [f"Assessed: n = {other.get('reports_assessed', 0)}", f"Excluded: n = {o_excl_tot}"]
            + [f"• {r.get('label', '')}: n = {r.get('count', 0)}" for r in o_excl],
            max_chars=36,
        )
        elems.append(_box(c3_x, y4, c3_w, h_row4, "Reports assessed (other methods)", o_ass_lines))
        # Connector from other methods assessed to Included box
        mid_y = y5 + h_row5 // 2
        elems.append(
            f'<polyline points="{c3_x + c3_w // 2},{y4 + h_row4} {c3_x + c3_w // 2},{mid_y} {c1_x + c1_w + 4},{mid_y}" '
            f'fill="none" stroke="#C8102E" stroke-width="1.6" marker-end="url(#arrow)"/>'
        )

    # Discrepancy audit banner if --allow-discrepancies triggered with issues
    if issue_lines:
        elems.append(_box(c1_x, y_alert, width - c1_x - 24, alert_h, "ARITHMETIC AUDIT FLAGS (RECONCILE BEFORE LOCKING)", issue_lines, fill="#FDF0F1", stroke="#8B0A1E", stroke_w=2.0))

    elems.append(
        f'<text x="{c1_x}" y="{footer_y}" font-family="Helvetica Neue, Arial, sans-serif" '
        f'font-size="10" fill="#5A5A5A">{_esc(data.get("footer_note", ""))}</text>'
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#C8102E"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>
  {chr(10).join("  " + e for e in elems)}
</svg>'''
    # Self-check valid XML before returning
    ET.fromstring(svg)
    return svg


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate PRISMA 2020 counts and generate SVG flow diagram.")
    parser.add_argument("--template", action="store_true", help="Print blank PRISMA 2020 JSON counts template and exit.")
    parser.add_argument("--counts", type=Path, help="Path to JSON file containing PRISMA 2020 counts.")
    parser.add_argument("--out", type=Path, help="Output SVG file path.")
    parser.add_argument("--check-only", action="store_true", help="Only validate arithmetic; do not write SVG.")
    parser.add_argument("--allow-discrepancies", action="store_true", help="Emit SVG with red audit flag box even if arithmetic issues exist.")
    args = parser.parse_args()

    if args.template:
        print(json.dumps(TEMPLATE, indent=2))
        return 0

    if not args.counts:
        parser.error("--counts is required unless --template is passed.")

    data = json.loads(args.counts.read_text(encoding="utf-8"))
    issues = validate_counts(data)

    if issues:
        print("PRISMA 2020 arithmetic discrepancies found:", file=sys.stderr)
        for iss in issues:
            print(f"  - {iss}", file=sys.stderr)
        if args.check_only or not args.allow_discrepancies:
            return 1
    else:
        print("PRISMA 2020 arithmetic check PASSED.")

    if args.check_only:
        return 0

    if not args.out:
        parser.error("--out is required unless --check-only or --template is passed.")

    svg = render_svg(data, issues if args.allow_discrepancies else [])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(f"Wrote valid PRISMA 2020 SVG: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

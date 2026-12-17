#!/usr/bin/env python3
"""Deterministic PRISMA 2020 flow diagram validator and SVG generator.

Validates two-column PRISMA 2020 arithmetic invariants (databases/registers vs
other methods) and emits a clean, non-overlapping SVG with pixel-calibrated
word wrapping and two style registers aligned with my-professional-style:
  - full        : Signal Red (#C8102E), Dark Grey (#2B2B2B), Light Grey (#F2F2F2)
  - publication : Strictly monochrome (#1A1A1A / #4A4A4A / #FFFFFF)

Usage:
    python scripts/prisma_flow.py --template
    python scripts/prisma_flow.py --counts counts.json --check-only
    python scripts/prisma_flow.py --counts counts.json --out prisma_flow.svg --style full
    python scripts/prisma_flow.py --counts counts.json --out prisma_flow_pub.svg --style publication
    python scripts/prisma_flow.py --counts counts.json --out prisma_flow_audit.svg --allow-discrepancies
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

THEMES: dict[str, dict[str, str]] = {
    "full": {
        "bg": "#FFFFFF",
        "title": "#2B2B2B",
        "subtitle": "#5A5A5A",
        "banner_db_fill": "#C8102E",
        "banner_db_stroke": "#C8102E",
        "banner_db_text": "#FFFFFF",
        "banner_om_fill": "#2B2B2B",
        "banner_om_stroke": "#2B2B2B",
        "banner_om_text": "#FFFFFF",
        "phase_fill": "#C8102E",
        "phase_stroke": "#C8102E",
        "phase_text": "#FFFFFF",
        "box_fill": "#F2F2F2",
        "box_stroke": "#C8102E",
        "excl_fill": "#FFFFFF",
        "excl_stroke": "#C8102E",
        "incl_fill": "#F2F2F2",
        "incl_stroke": "#C8102E",
        "heading": "#2B2B2B",
        "text": "#2B2B2B",
        "arrow": "#C8102E",
        "alert_fill": "#FDF0F1",
        "alert_stroke": "#8B0A1E",
        "footer": "#5A5A5A",
        "font": "Helvetica Neue, Helvetica, Arial, sans-serif",
    },
    "publication": {
        "bg": "#FFFFFF",
        "title": "#1A1A1A",
        "subtitle": "#4A4A4A",
        "banner_db_fill": "#FFFFFF",
        "banner_db_stroke": "#1A1A1A",
        "banner_db_text": "#1A1A1A",
        "banner_om_fill": "#FFFFFF",
        "banner_om_stroke": "#1A1A1A",
        "banner_om_text": "#1A1A1A",
        "phase_fill": "#FFFFFF",
        "phase_stroke": "#1A1A1A",
        "phase_text": "#1A1A1A",
        "box_fill": "#FFFFFF",
        "box_stroke": "#1A1A1A",
        "excl_fill": "#FFFFFF",
        "excl_stroke": "#1A1A1A",
        "incl_fill": "#FFFFFF",
        "incl_stroke": "#1A1A1A",
        "heading": "#1A1A1A",
        "text": "#1A1A1A",
        "arrow": "#1A1A1A",
        "alert_fill": "#F5F5F5",
        "alert_stroke": "#1A1A1A",
        "footer": "#4A4A4A",
        "font": "Helvetica Neue, Helvetica, Arial, sans-serif",
    },
}

TEMPLATE: dict[str, Any] = {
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
        {"label": "Wrong population", "count": 0},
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

BODY_FONT_SIZE = 11.0
LINE_H = 15.0
BOX_PAD_X = 12.0
CONT_INDENT = 8.0


def _int(d: dict[str, Any], key: str, default: int = 0) -> int:
    val = d.get(key, default)
    if val is None:
        return default
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"Field '{key}' must be a non-negative integer, got {val!r}")
    return val


def _reason_count(item: dict[str, Any]) -> int:
    if "count" in item:
        return _int(item, "count")
    return _int(item, "n")


def _reason_label(item: dict[str, Any]) -> str:
    return str(item.get("label") or item.get("reason") or "Unspecified reason")


def validate_counts(data: dict[str, Any]) -> list[str]:
    """Return list of arithmetic/structural discrepancies (empty if valid)."""
    issues: list[str] = []

    db_total = sum(_int(d, "count") for d in data.get("databases", []))
    reg_total = sum(_int(r, "count") for r in data.get("registers", []))
    ident_db_reg = db_total + reg_total

    rem = data.get("removed_before_screening", {})
    rem_total = (
        _int(rem, "duplicates")
        + _int(rem, "automation_ineligible")
        + _int(rem, "other_reasons")
        + _int(rem, "deferred_by_cap")
    )

    screened = _int(data, "records_screened")
    expected_screened = ident_db_reg - rem_total
    if screened != expected_screened:
        issues.append(
            f"D1 (Identification -> Screening): Databases+Registers ({ident_db_reg}) "
            f"- Removed before screening ({rem_total}) = {expected_screened}, "
            f"but records_screened = {screened} (delta {screened - expected_screened:+d})."
        )

    excl_ta = _int(data, "records_excluded_ta")
    ta_breakdown = data.get("ta_exclusion_breakdown", [])
    if ta_breakdown:
        ta_sum = sum(_reason_count(x) for x in ta_breakdown)
        if ta_sum != excl_ta:
            issues.append(
                f"T/A breakdown mismatch: sum of ta_exclusion_breakdown ({ta_sum}) "
                f"!= records_excluded_ta ({excl_ta})."
            )

    sought_db = _int(data, "reports_sought_db")
    expected_sought_db = screened - excl_ta
    if sought_db != expected_sought_db:
        issues.append(
            f"D2 (Screening -> Retrieval): records_screened ({screened}) "
            f"- records_excluded_ta ({excl_ta}) = {expected_sought_db}, "
            f"but reports_sought_db = {sought_db} (delta {sought_db - expected_sought_db:+d})."
        )

    not_ret_db = _int(data, "reports_not_retrieved_db")
    assessed_db = _int(data, "reports_assessed_db")
    expected_assessed_db = sought_db - not_ret_db
    if assessed_db != expected_assessed_db:
        issues.append(
            f"Retrieval -> Eligibility mismatch: reports_sought_db ({sought_db}) "
            f"- reports_not_retrieved_db ({not_ret_db}) = {expected_assessed_db}, "
            f"but reports_assessed_db = {assessed_db}."
        )

    ft_reasons_db = data.get("reports_excluded_db_reasons", [])
    excl_db_sum = sum(_reason_count(r) for r in ft_reasons_db)
    if "reports_excluded_db_total" in data and data["reports_excluded_db_total"] is not None:
        declared_excl_db = _int(data, "reports_excluded_db_total")
        if declared_excl_db != excl_db_sum:
            issues.append(
                f"D3 (Full-text exclusion reasons): declared reports_excluded_db_total ({declared_excl_db}) "
                f"!= sum of itemized reasons ({excl_db_sum}, delta {excl_db_sum - declared_excl_db:+d})."
            )
        excl_db_effective = declared_excl_db
    else:
        excl_db_effective = excl_db_sum

    remaining_db = assessed_db - excl_db_effective
    if remaining_db < 0:
        issues.append(
            f"Databases: excluded reports ({excl_db_effective}) exceed reports_assessed_db ({assessed_db})."
        )

    other = data.get("other_methods", {}) or {}
    other_enabled = bool(other.get("enabled", False)) or bool(other.get("sources"))
    remaining_other = 0
    if other_enabled:
        other_ident = sum(_int(s, "count") for s in other.get("sources", []))
        other_sought = _int(other, "reports_sought")
        if other_ident and other_sought != other_ident:
            issues.append(
                f"Other-methods identification ({other_ident}) != reports_sought ({other_sought})."
            )
        other_not_ret = _int(other, "reports_not_retrieved")
        other_assessed = _int(other, "reports_assessed")
        if other_assessed != other_sought - other_not_ret:
            issues.append(
                f"Other-methods sought ({other_sought}) - not_retrieved ({other_not_ret}) "
                f"!= assessed ({other_assessed})."
            )
        other_excl_sum = sum(_reason_count(r) for r in other.get("reports_excluded_reasons", []))
        if "reports_excluded_total" in other and other["reports_excluded_total"] is not None:
            decl_o = _int(other, "reports_excluded_total")
            if decl_o != other_excl_sum:
                issues.append(
                    f"Other-methods excluded total ({decl_o}) != itemized sum ({other_excl_sum})."
                )
            remaining_other = other_assessed - decl_o
        else:
            remaining_other = other_assessed - other_excl_sum
        if remaining_other < 0:
            issues.append(
                f"Other-methods excluded reports exceed reports_assessed ({other_assessed})."
            )

    inc = data.get("included", {})
    studies_inc = _int(inc, "studies_included")
    reports_inc = _int(inc, "reports_included", studies_inc)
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
    if ma_n is not None:
        ma_val = _int(inc, "studies_meta_analysis")
        if ma_val > studies_inc:
            issues.append(
                f"studies_meta_analysis ({ma_val}) cannot exceed studies_included ({studies_inc})."
            )

    return issues


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _est_text_px(text: str, font_size: float = BODY_FONT_SIZE, bold: bool = False) -> float:
    """Conservative pixel-width estimate for Helvetica Neue / Arial sans-serif."""
    em = 0.0
    for ch in text:
        if ch in "iIljft1.,:;()|! '/-":
            em += 0.34
        elif ch in "mwMW@%":
            em += 0.88
        elif ch.isupper():
            em += 0.72
        else:
            em += 0.56
    # 6% safety margin for cross-platform font metric variation
    scale = 1.12 if bold else 1.06
    return em * font_size * scale


def _wrap_single_px(line: str, max_px: float, font_size: float = BODY_FONT_SIZE) -> list[tuple[str, float]]:
    """Wrap one logical line to (text, x_indent) tuples fitting inside max_px."""
    if _est_text_px(line, font_size) <= max_px:
        return [(line, 0.0)]

    # Keep "(n = 123)" atomic so parenthetical counts never split across lines
    words = re.findall(r"\(n\s*=\s*[^)]+\)|\S+", line)
    if not words:
        return [("", 0.0)]

    out: list[tuple[str, float]] = []
    cur = ""
    indent = 0.0
    avail = max_px

    for word in words:
        cand = f"{cur} {word}".strip() if cur else word
        if _est_text_px(cand, font_size) <= avail:
            cur = cand
            continue
        if cur:
            out.append((cur, indent))
            indent = CONT_INDENT
            avail = max_px - indent
            cur = ""
        if _est_text_px(word, font_size) <= avail:
            cur = word
        else:
            chunk = ""
            for ch in word:
                if chunk and _est_text_px(chunk + ch, font_size) > avail:
                    out.append((chunk, indent))
                    indent = CONT_INDENT
                    avail = max_px - indent
                    chunk = ch
                else:
                    chunk += ch
            cur = chunk

    if cur:
        out.append((cur, indent))
    return out


def _wrap_lines_px(lines: list[str], box_w: float, font_size: float = BODY_FONT_SIZE) -> list[tuple[str, float]]:
    max_px = box_w - 2.0 * BOX_PAD_X
    out: list[tuple[str, float]] = []
    for line in lines:
        out.extend(_wrap_single_px(line, max_px, font_size))
    return out


def _box(
    x: int,
    y: int,
    w: int,
    h: int,
    heading: str,
    body_lines: list[tuple[str, float]],
    theme: dict[str, str],
    fill: str,
    stroke: str,
    stroke_w: float = 1.4,
    banner_text_color: str | None = None,
) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" ry="5" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
    ]
    if banner_text_color is not None:
        parts.append(
            f'<text x="{x + 12}" y="{y + 18}" font-family="{theme["font"]}" '
            f'font-size="12" font-weight="700" fill="{banner_text_color}">{_esc(heading)}</text>'
        )
        return "\n  ".join(parts)

    text_y = y + 20.0
    parts.append(
        f'<text x="{x + BOX_PAD_X:.1f}" y="{text_y:.1f}" font-family="{theme["font"]}" '
        f'font-size="12" font-weight="700" fill="{theme["heading"]}">{_esc(heading)}</text>'
    )
    text_y += 18.0

    for line, indent in body_lines:
        parts.append(
            f'<text x="{x + BOX_PAD_X + indent:.1f}" y="{text_y:.1f}" font-family="{theme["font"]}" '
            f'font-size="{BODY_FONT_SIZE:.0f}" fill="{theme["text"]}">{_esc(line)}</text>'
        )
        text_y += LINE_H
    return "\n  ".join(parts)


def _arrow(x1: int, y1: int, x2: int, y2: int, color: str) -> str:
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{color}" stroke-width="1.5" marker-end="url(#arrow)"/>'
    )


def render_svg(data: dict[str, Any], issues: list[str], style: str = "full") -> str:
    if style not in THEMES:
        raise ValueError(f"Unknown style '{style}'. Expected one of {list(THEMES)}")
    theme = THEMES[style]

    other = data.get("other_methods", {}) or {}
    other_enabled = bool(other.get("enabled", False)) or bool(other.get("sources"))

    # Column X layout
    phase_x, phase_w = 18, 36
    c1_x, c1_w = 72, 370
    c2_x, c2_w = 482, 370
    c3_x, c3_w = 886, 310
    width = 1220 if other_enabled else 920

    # Prepare pixel-wrapped text blocks and compute dynamic box heights
    db_list = data.get("databases", [])
    reg_list = data.get("registers", [])
    db_sum = sum(_int(d, "count") for d in db_list)
    reg_sum = sum(_int(r, "count") for r in reg_list)
    db_reg_sum = db_sum + reg_sum

    ident_raw = [f"Databases (n = {db_sum}):"] + [f"• {d['name']} (n = {d['count']})" for d in db_list]
    if reg_list:
        ident_raw += [f"Registers (n = {reg_sum}):"] + [f"• {r['name']} (n = {r['count']})" for r in reg_list]
    ident_raw.append(f"Combined total (n = {db_reg_sum})")
    ident_lines = _wrap_lines_px(ident_raw, c1_w)

    rem = data.get("removed_before_screening", {})
    rem_raw = [f"• Duplicate records removed (n = {_int(rem, 'duplicates')})"]
    if _int(rem, "automation_ineligible"):
        rem_raw.append(f"• Marked ineligible by automation (n = {_int(rem, 'automation_ineligible')})")
    if _int(rem, "other_reasons"):
        rem_raw.append(f"• Removed for other reasons (n = {_int(rem, 'other_reasons')})")
    if _int(rem, "deferred_by_cap"):
        rem_raw.append(f"• Deferred by screening cap (n = {_int(rem, 'deferred_by_cap')})")
    rem_lines = _wrap_lines_px(rem_raw, c2_w)

    o_src_lines = (
        _wrap_lines_px([f"• {s['name']} (n = {s['count']})" for s in other.get("sources", [])], c3_w)
        if other_enabled
        else []
    )
    h_row1 = max(92, int(48 + LINE_H * max(len(ident_lines), len(rem_lines), len(o_src_lines))))

    screened_lines = _wrap_lines_px([f"n = {_int(data, 'records_screened')}"], c1_w)
    ta_excl_lines = _wrap_lines_px(
        [f"Total excluded (n = {_int(data, 'records_excluded_ta')})"]
        + [f"• {_reason_label(x)} (n = {_reason_count(x)})" for x in data.get("ta_exclusion_breakdown", [])],
        c2_w,
    )
    h_row2 = max(78, int(48 + LINE_H * max(len(screened_lines), len(ta_excl_lines))))

    sought_lines = _wrap_lines_px([f"n = {_int(data, 'reports_sought_db')}"], c1_w)
    not_ret_lines = _wrap_lines_px([f"n = {_int(data, 'reports_not_retrieved_db')}"], c2_w)
    o_sought_lines = (
        _wrap_lines_px(
            [f"Sought (n = {_int(other, 'reports_sought')})", f"Not retrieved (n = {_int(other, 'reports_not_retrieved')})"],
            c3_w,
        )
        if other_enabled
        else []
    )
    h_row3 = max(70, int(48 + LINE_H * max(len(sought_lines), len(not_ret_lines), len(o_sought_lines))))

    assessed_lines = _wrap_lines_px([f"n = {_int(data, 'reports_assessed_db')}"], c1_w)
    ft_reasons = data.get("reports_excluded_db_reasons", [])
    excl_db_tot = (
        _int(data, "reports_excluded_db_total")
        if data.get("reports_excluded_db_total") is not None
        else sum(_reason_count(r) for r in ft_reasons)
    )
    # Plain-English labels only (never prepend internal Code X: prefixes in rendered diagrams)
    ft_excl_lines = _wrap_lines_px(
        [f"Total excluded (n = {excl_db_tot})"]
        + [f"• {_reason_label(r)} (n = {_reason_count(r)})" for r in ft_reasons],
        c2_w,
    )
    o_excl = other.get("reports_excluded_reasons", [])
    o_excl_tot = (
        _int(other, "reports_excluded_total")
        if other.get("reports_excluded_total") is not None
        else sum(_reason_count(r) for r in o_excl)
    )
    o_ass_lines = (
        _wrap_lines_px(
            [f"Assessed (n = {_int(other, 'reports_assessed')})", f"Excluded (n = {o_excl_tot})"]
            + [f"• {_reason_label(r)} (n = {_reason_count(r)})" for r in o_excl],
            c3_w,
        )
        if other_enabled
        else []
    )
    h_row4 = max(86, int(48 + LINE_H * max(len(assessed_lines), len(ft_excl_lines), len(o_ass_lines))))

    inc = data.get("included", {})
    inc_raw = [
        f"• Studies included in review (n = {_int(inc, 'studies_included')})",
        f"• Reports of included studies (n = {_int(inc, 'reports_included', _int(inc, 'studies_included'))})",
    ]
    if inc.get("studies_meta_analysis") is not None:
        inc_raw.append(f"• Studies in meta-analysis (n = {_int(inc, 'studies_meta_analysis')})")
    if inc.get("note"):
        inc_raw.append(str(inc["note"]))
    inc_lines = _wrap_lines_px(inc_raw, c1_w)
    h_row5 = max(84, int(48 + LINE_H * len(inc_lines)))

    # Y coordinates
    y_banner = 82
    y1 = y_banner + 38
    y2 = y1 + h_row1 + 28
    y3 = y2 + h_row2 + 28
    y4 = y3 + h_row3 + 28
    y5 = y4 + h_row4 + 32

    alert_w = width - c1_x - 24
    issue_lines = _wrap_lines_px([f"• {iss}" for iss in issues], alert_w) if issues else []
    alert_h = int(42 + LINE_H * len(issue_lines)) if issue_lines else 0
    y_alert = y5 + h_row5 + 22
    footer_y = (y_alert + alert_h + 24) if issue_lines else (y5 + h_row5 + 32)
    height = footer_y + 20

    elems: list[str] = []
    # Title & subtitle
    elems.append(
        f'<text x="{width // 2}" y="32" text-anchor="middle" '
        f'font-family="{theme["font"]}" font-size="18" font-weight="700" fill="{theme["title"]}">'
        f'{_esc(data.get("title", "PRISMA 2020 Flow Diagram"))}</text>'
    )
    elems.append(
        f'<text x="{width // 2}" y="54" text-anchor="middle" '
        f'font-family="{theme["font"]}" font-size="12" fill="{theme["subtitle"]}">'
        f'{_esc(data.get("subtitle", ""))}</text>'
    )

    # Column header banners
    elems.append(
        _box(
            c1_x,
            y_banner,
            c1_w + 40 + c2_w,
            26,
            "Identification of studies via databases and registers",
            [],
            theme,
            fill=theme["banner_db_fill"],
            stroke=theme["banner_db_stroke"],
            banner_text_color=theme["banner_db_text"],
        )
    )
    if other_enabled:
        elems.append(
            _box(
                c3_x,
                y_banner,
                c3_w,
                26,
                "Via other methods",
                [],
                theme,
                fill=theme["banner_om_fill"],
                stroke=theme["banner_om_stroke"],
                banner_text_color=theme["banner_om_text"],
            )
        )

    # Phase vertical sidebars
    phases = [
        ("IDENTIFICATION", y1, h_row1),
        ("SCREENING", y2, (y4 + h_row4) - y2),
        ("INCLUDED", y5, h_row5),
    ]
    for label, py, ph in phases:
        cy = py + ph // 2
        cx = phase_x + phase_w // 2
        elems.append(
            f'<rect x="{phase_x}" y="{py}" width="{phase_w}" height="{ph}" rx="5" '
            f'fill="{theme["phase_fill"]}" stroke="{theme["phase_stroke"]}" stroke-width="1.2"/>'
        )
        elems.append(
            f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
            f'transform="rotate(-90 {cx} {cy})" font-family="{theme["font"]}" '
            f'font-size="11" font-weight="700" letter-spacing="1.2" fill="{theme["phase_text"]}">{label}</text>'
        )

    # Left + Middle boxes (Databases & Registers track)
    elems.append(_box(c1_x, y1, c1_w, h_row1, "Records identified from:", ident_lines, theme, theme["box_fill"], theme["box_stroke"]))
    elems.append(_box(c2_x, y1, c2_w, h_row1, "Records removed before screening:", rem_lines, theme, theme["excl_fill"], theme["excl_stroke"]))
    elems.append(_arrow(c1_x + c1_w, y1 + h_row1 // 2, c2_x - 2, y1 + h_row1 // 2, theme["arrow"]))
    elems.append(_arrow(c1_x + c1_w // 2, y1 + h_row1, c1_x + c1_w // 2, y2 - 2, theme["arrow"]))

    elems.append(_box(c1_x, y2, c1_w, h_row2, "Records screened (Title / Abstract)", screened_lines, theme, theme["box_fill"], theme["box_stroke"]))
    elems.append(_box(c2_x, y2, c2_w, h_row2, "Records excluded", ta_excl_lines, theme, theme["excl_fill"], theme["excl_stroke"]))
    elems.append(_arrow(c1_x + c1_w, y2 + h_row2 // 2, c2_x - 2, y2 + h_row2 // 2, theme["arrow"]))
    elems.append(_arrow(c1_x + c1_w // 2, y2 + h_row2, c1_x + c1_w // 2, y3 - 2, theme["arrow"]))

    elems.append(_box(c1_x, y3, c1_w, h_row3, "Reports sought for retrieval", sought_lines, theme, theme["box_fill"], theme["box_stroke"]))
    elems.append(_box(c2_x, y3, c2_w, h_row3, "Reports not retrieved", not_ret_lines, theme, theme["excl_fill"], theme["excl_stroke"]))
    elems.append(_arrow(c1_x + c1_w, y3 + h_row3 // 2, c2_x - 2, y3 + h_row3 // 2, theme["arrow"]))
    elems.append(_arrow(c1_x + c1_w // 2, y3 + h_row3, c1_x + c1_w // 2, y4 - 2, theme["arrow"]))

    elems.append(_box(c1_x, y4, c1_w, h_row4, "Reports assessed for eligibility", assessed_lines, theme, theme["box_fill"], theme["box_stroke"]))
    elems.append(_box(c2_x, y4, c2_w, h_row4, "Reports excluded (with reasons)", ft_excl_lines, theme, theme["excl_fill"], theme["excl_stroke"]))
    elems.append(_arrow(c1_x + c1_w, y4 + h_row4 // 2, c2_x - 2, y4 + h_row4 // 2, theme["arrow"]))
    elems.append(_arrow(c1_x + c1_w // 2, y4 + h_row4, c1_x + c1_w // 2, y5 - 2, theme["arrow"]))

    # Included box
    elems.append(_box(c1_x, y5, c1_w, h_row5, "Studies included in review", inc_lines, theme, theme["incl_fill"], theme["incl_stroke"], stroke_w=2.0))

    # Right column (Other methods)
    if other_enabled:
        elems.append(_box(c3_x, y1, c3_w, h_row1, "Records from other methods:", o_src_lines, theme, theme["box_fill"], theme["box_stroke"]))
        elems.append(_arrow(c3_x + c3_w // 2, y1 + h_row1, c3_x + c3_w // 2, y3 - 2, theme["arrow"]))

        elems.append(_box(c3_x, y3, c3_w, h_row3, "Reports sought (other methods)", o_sought_lines, theme, theme["box_fill"], theme["box_stroke"]))
        elems.append(_arrow(c3_x + c3_w // 2, y3 + h_row3, c3_x + c3_w // 2, y4 - 2, theme["arrow"]))

        elems.append(_box(c3_x, y4, c3_w, h_row4, "Reports assessed (other methods)", o_ass_lines, theme, theme["box_fill"], theme["box_stroke"]))
        mid_y = y5 + h_row5 // 2
        elems.append(
            f'<polyline points="{c3_x + c3_w // 2},{y4 + h_row4} {c3_x + c3_w // 2},{mid_y} {c1_x + c1_w + 4},{mid_y}" '
            f'fill="none" stroke="{theme["arrow"]}" stroke-width="1.5" marker-end="url(#arrow)"/>'
        )

    # Discrepancy audit banner if --allow-discrepancies triggered with issues
    if issue_lines:
        elems.append(
            _box(
                c1_x,
                y_alert,
                alert_w,
                alert_h,
                "ARITHMETIC AUDIT FLAGS (RECONCILE BEFORE LOCKING)",
                issue_lines,
                theme,
                fill=theme["alert_fill"],
                stroke=theme["alert_stroke"],
                stroke_w=2.0,
            )
        )

    elems.append(
        f'<text x="{c1_x}" y="{footer_y}" font-family="{theme["font"]}" '
        f'font-size="10" fill="{theme["footer"]}">{_esc(data.get("footer_note", ""))}</text>'
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{theme["arrow"]}"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="{width}" height="{height}" fill="{theme["bg"]}"/>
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
    parser.add_argument("--style", choices=sorted(THEMES), default="full", help="Visual register (full or publication).")
    parser.add_argument("--check-only", action="store_true", help="Only validate arithmetic; do not write SVG.")
    parser.add_argument("--allow-discrepancies", action="store_true", help="Emit SVG with audit flag box even if arithmetic issues exist.")
    args = parser.parse_args()

    if args.template:
        print(json.dumps(TEMPLATE, indent=2))
        return 0

    if not args.counts:
        parser.error("--counts is required unless --template is passed.")

    data = json.loads(args.counts.read_text(encoding="utf-8-sig"))
    try:
        issues = validate_counts(data)
    except ValueError as exc:
        print(f"PRISMA 2020 schema error: {exc}", file=sys.stderr)
        return 1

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

    svg = render_svg(data, issues if args.allow_discrepancies else [], style=args.style)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(f"Wrote valid PRISMA 2020 SVG ({args.style}): {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

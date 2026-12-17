"""Dual-Link Layer 1 Tracker generator: CSV + 3-tab Google Sheets-ready XLSX (v0.1.0)."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
from typing import Any

from scripts.common import AUDIENCE_SCOPES
from scripts.map_layer1 import DEFAULT_RULES_PATH, load_mapping_rules, map_snapshot_to_content
from scripts.scrape_legacy import load_snapshot

try:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

CSV_COLUMNS = [
    "page_id",
    "legacy_title",
    "legacy_breadcrumb",
    "old_live_url",
    "new_draft_url",
    "proposed_theme",
    "proposed_topic",
    "sidebar_level",
    "audience_scope",
    "charlotte_master_ref",
    "layer1_status",
    "priority_flag",
    "layer1_review_decision",
    "layer1_suggested_move",
    "layer1_reviewer_notes",
    "layer1_5_decision",
    "layer1_5_candidate_note",
    "redirect_target_url",
]

LAYER1_REVIEW_OPTIONS = ["Approve Placement", "Move Elsewhere", "Needs Discussion"]
LAYER1_5_OPTIONS = [
    "Keep as Level 3/4 Page",
    "Fold into (+) Accordion",
    "Merge into Parent Page",
    "Retire / Redirect",
]


def _join_base_url(base_url: str, draft_path: str) -> str:
    """Combine a configurable draft base URL with a page's root-relative draft path (preserving #fragments)."""
    if not draft_path:
        return (base_url or "").rstrip("/") + "/" if base_url else "/"
    if draft_path.startswith(("http://", "https://")):
        return draft_path
    clean_base = (base_url or "").rstrip("/")
    clean_path = "/" + draft_path.lstrip("/")
    return f"{clean_base}{clean_path}" if clean_base else clean_path


def export_tracker_csv(
    tracker_rows: list[dict[str, Any]],
    csv_path: Path | str = Path("data/site_map_tracker.csv"),
    base_url: str = "http://localhost:8000",
) -> Path:
    """Write the Dual-Link Layer 1 / 1.5 Tracker CSV (preserving reviewer decisions)."""
    out = Path(csv_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in tracker_rows:
            redir = row.get("redirect_target_url", "")
            redir_resolved = _join_base_url(base_url, redir) if redir.startswith("/") else redir
            writer.writerow(
                {
                    "page_id": row["page_id"],
                    "legacy_title": row["legacy_title"],
                    "legacy_breadcrumb": row["legacy_breadcrumb"],
                    "old_live_url": row.get("old_live_url", ""),
                    "new_draft_url": _join_base_url(base_url, row["new_draft_path"]),
                    "proposed_theme": row["proposed_theme"],
                    "proposed_topic": row["proposed_topic"],
                    "sidebar_level": row["sidebar_level"],
                    "audience_scope": row["audience_scope"],
                    "charlotte_master_ref": row.get("charlotte_master_ref", ""),
                    "layer1_status": row["layer1_status"],
                    "priority_flag": row["priority_flag"],
                    "layer1_review_decision": row.get("layer1_review_decision", ""),
                    "layer1_suggested_move": row.get("layer1_suggested_move", ""),
                    "layer1_reviewer_notes": row.get("layer1_reviewer_notes", ""),
                    "layer1_5_decision": row.get("layer1_5_decision", ""),
                    "layer1_5_candidate_note": row.get("layer1_5_candidate_note", ""),
                    "redirect_target_url": redir_resolved,
                }
            )
    return out


def _style_header_row(ws: Any, fill_hex: str = "231F20") -> None:
    header_fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"


def _set_hyperlink(cell: Any, url: str) -> None:
    if url and url.startswith(("http://", "https://")):
        cell.value = url
        cell.hyperlink = url
        cell.font = Font(name="Arial", size=10, color="0563C1", underline="single")
    else:
        cell.value = url or ""
        cell.font = Font(name="Arial", size=10)


def _apply_column_widths(ws: Any, widths: dict[int, int]) -> None:
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def export_tracker_xlsx(
    tracker_rows: list[dict[str, Any]],
    pages: list[dict[str, Any]],
    xlsx_path: Path | str = Path("data/LWS_Layer1_Restructuring_Review.xlsx"),
    base_url: str = "http://localhost:8000",
    rules: dict[str, Any] | None = None,
    gap_summary: dict[str, Any] | None = None,
) -> Path | None:
    """Write a 3-tab Google Sheets-ready Excel workbook with dropdown validations."""
    if not HAS_OPENPYXL:
        print(
            "Warning: openpyxl is not installed; skipping .xlsx export (CSV exported cleanly).",
            file=sys.stderr,
        )
        return None

    rules = rules or load_mapping_rules()
    out = Path(xlsx_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    body_font = Font(name="Arial", size=10)
    bold_font = Font(name="Arial", size=10, bold=True)
    prio_fill = PatternFill(start_color="FFF4CC", end_color="FFF4CC", fill_type="solid")
    dup_fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
    hub_fill = PatternFill(start_color="EDF4FA", end_color="EDF4FA", fill_type="solid")
    wrap_top = Alignment(horizontal="left", vertical="top", wrap_text=True)

    # ------------------------------------------------------------------
    # Tab 1: START HERE - Priority Decisions (P-01..P-10)
    # ------------------------------------------------------------------
    ws1 = wb.active
    ws1.title = "START HERE - Priority Decisions"
    ws1_headers = [
        "Priority ID",
        "Decision Topic",
        "Old Live MUN URL",
        "Current New Draft URL",
        "Proposed Merged Strawman",
        "Team Preference",
        "Comments",
        "Final Decision",
    ]
    ws1.append(ws1_headers)
    _style_header_row(ws1, fill_hex="862633")

    for item in rules.get("priority_decisions", []):
        row_idx = ws1.max_row + 1
        draft_url = _join_base_url(base_url, item["draft_path"])
        ws1.append(
            [
                item["priority_id"],
                item["decision_topic"],
                item["old_live_url"],
                draft_url,
                item["proposed_strawman"],
                "",
                "",
                "",
            ]
        )
        for col in range(1, 9):
            cell = ws1.cell(row=row_idx, column=col)
            cell.font = bold_font if col == 1 else body_font
            cell.alignment = wrap_top
        _set_hyperlink(ws1.cell(row=row_idx, column=3), item["old_live_url"])
        _set_hyperlink(ws1.cell(row=row_idx, column=4), draft_url)
        ws1.cell(row=row_idx, column=1).fill = prio_fill

    ws1.auto_filter.ref = f"A1:H{ws1.max_row}"
    _apply_column_widths(ws1, {1: 12, 2: 34, 3: 42, 4: 42, 5: 48, 6: 22, 7: 30, 8: 22})

    # ------------------------------------------------------------------
    # Tab 2: Full Legacy Tracker (Old-New)
    # ------------------------------------------------------------------
    ws2 = wb.create_sheet(title="Full Legacy Tracker (Old-New)")
    ws2_headers = [
        "Page ID",
        "Legacy Title",
        "Legacy Breadcrumb",
        "Old Live MUN URL",
        "New Draft URL",
        "Proposed Theme",
        "Proposed Topic",
        "Sidebar Level (1-4)",
        "Audience Scope",
        "Charlotte MASTER Ref",
        "Layer 1 Status",
        "Priority Flag",
        "Layer 1 Review Decision",
        "Suggested Theme/Topic (if moving)",
        "Reviewer Name & Notes",
        "Layer 1.5 Decision",
        "Layer 1.5 Candidate Note",
        "Final Redirect Target URL",
    ]
    ws2.append(ws2_headers)
    _style_header_row(ws2, fill_hex="231F20")

    for row in tracker_rows:
        row_idx = ws2.max_row + 1
        draft_url = _join_base_url(base_url, row["new_draft_path"])
        redir_raw = row.get("redirect_target_url", "")
        redir_url = _join_base_url(base_url, redir_raw) if redir_raw.startswith("/") else redir_raw
        ws2.append(
            [
                row["page_id"],
                row["legacy_title"],
                row["legacy_breadcrumb"],
                row.get("old_live_url", ""),
                draft_url,
                row["proposed_theme"],
                row["proposed_topic"],
                int(row["sidebar_level"]),
                row["audience_scope"],
                row.get("charlotte_master_ref", ""),
                row["layer1_status"],
                row["priority_flag"],
                row.get("layer1_review_decision", ""),
                row.get("layer1_suggested_move", ""),
                row.get("layer1_reviewer_notes", ""),
                row.get("layer1_5_decision", ""),
                row.get("layer1_5_candidate_note", ""),
                redir_url,
            ]
        )
        is_prio = str(row["priority_flag"]).startswith("P-")
        is_dup = row["layer1_status"] == "Duplicate Menu Link"
        is_hub = row["layer1_status"] == "New Theme/Topic Hub"

        for col in range(1, 19):
            cell = ws2.cell(row=row_idx, column=col)
            cell.font = bold_font if col == 1 else body_font
            cell.alignment = wrap_top
            if is_prio:
                cell.fill = prio_fill
            elif is_dup:
                cell.fill = dup_fill
            elif is_hub:
                cell.fill = hub_fill

        _set_hyperlink(ws2.cell(row=row_idx, column=4), row.get("old_live_url", ""))
        _set_hyperlink(ws2.cell(row=row_idx, column=5), draft_url)
        if redir_url.startswith(("http://", "https://")):
            _set_hyperlink(ws2.cell(row=row_idx, column=18), redir_url)

    last_row = max(2, ws2.max_row)
    dv_audience = DataValidation(
        type="list", formula1=f'"{",".join(AUDIENCE_SCOPES)}"', allow_blank=True
    )
    dv_l1 = DataValidation(
        type="list", formula1=f'"{",".join(LAYER1_REVIEW_OPTIONS)}"', allow_blank=True
    )
    dv_l15 = DataValidation(
        type="list", formula1=f'"{",".join(LAYER1_5_OPTIONS)}"', allow_blank=True
    )
    ws2.add_data_validation(dv_audience)
    ws2.add_data_validation(dv_l1)
    ws2.add_data_validation(dv_l15)
    dv_audience.add(f"I2:I{last_row}")
    dv_l1.add(f"M2:M{last_row}")
    dv_l15.add(f"P2:P{last_row}")

    ws2.auto_filter.ref = f"A1:R{last_row}"
    _apply_column_widths(
        ws2,
        {
            1: 14,
            2: 30,
            3: 44,
            4: 44,
            5: 44,
            6: 24,
            7: 26,
            8: 12,
            9: 18,
            10: 28,
            11: 22,
            12: 12,
            13: 20,
            14: 26,
            15: 28,
            16: 24,
            17: 38,
            18: 34,
        },
    )

    # ------------------------------------------------------------------
    # Tab 3: Theme Roll-Up & Gap Check
    # ------------------------------------------------------------------
    ws3 = wb.create_sheet(title="Theme Roll-Up & Gap Check")
    ws3_headers = [
        "Theme",
        "Level 3 Topic",
        "Draft URL",
        "Active Pages / Folded Accordions",
        "Active Pages & Folded Items",
        "Internal MarComm Gap-Audit Status & Checklist (Verify in L1.5 / L3)",
    ]
    ws3.append(ws3_headers)
    _style_header_row(ws3, fill_hex="63666A")

    gaps_by_topic: dict[str, list[dict[str, Any]]] = {}
    if gap_summary:
        for f in gap_summary.get("findings", []):
            gaps_by_topic.setdefault(f["target_path"], []).append(f)

    l3_topics = [p for p in pages if p["sidebar_level"] == 3]
    checklist_by_slug = {
        top["slug"]: top.get("gap_checklist", "")
        for theme in rules["themes"]
        for top in theme["topics"]
    }
    for top_page in l3_topics:
        topic_path = top_page["new_draft_path"]
        matching_l4 = [
            p for p in pages if p.get("parent_path") == topic_path and p["sidebar_level"] == 4
        ]
        folded_titles = [
            it["title"]
            for b in top_page.get("blocks", [])
            if b.get("type") == "accordion_group"
            for it in b.get("items", [])
        ]
        summary_count = f"{1 + len(matching_l4)} pages / {len(folded_titles)} accordions"
        parts = []
        if matching_l4:
            parts.append("L4 Subpages: " + "; ".join(p["title"] for p in matching_l4))
        if folded_titles:
            parts.append("Folded (+) Accordions: " + "; ".join(folded_titles))
        detail_str = " | ".join(parts) if parts else "(Single Topic page — no L4 children)"

        topic_gaps = gaps_by_topic.get(topic_path, [])
        if topic_gaps:
            missing_gaps = [g["natural_heading"] for g in topic_gaps if g["status"] == "Missing"]
            gap_text = (
                f"Missing ({len(missing_gaps)}/{len(topic_gaps)}): " + "; ".join(missing_gaps)
                if missing_gaps
                else f"Covered ({len(topic_gaps)}/{len(topic_gaps)} checks)"
            )
        else:
            gap_text = checklist_by_slug.get(top_page["slug"], "")

        row_idx = ws3.max_row + 1
        draft_url = _join_base_url(base_url, topic_path)
        ws3.append(
            [
                top_page["proposed_theme"],
                top_page["title"],
                draft_url,
                summary_count,
                detail_str,
                gap_text,
            ]
        )
        for col in range(1, 7):
            cell = ws3.cell(row=row_idx, column=col)
            cell.font = bold_font if col in (1, 2) else body_font
            cell.alignment = wrap_top
        _set_hyperlink(ws3.cell(row=row_idx, column=3), draft_url)

    ws3.auto_filter.ref = f"A1:F{ws3.max_row}"
    _apply_column_widths(ws3, {1: 26, 2: 28, 3: 42, 4: 14, 5: 50, 6: 54})

    wb.save(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Layer 1 CSV and 3-tab XLSX tracker.")
    parser.add_argument("--snapshot-dir", default="legacy_snapshot", help="Snapshot directory")
    parser.add_argument("--rules", default=str(DEFAULT_RULES_PATH), help="Mapping rules JSON")
    parser.add_argument("--csv-out", default="data/site_map_tracker.csv", help="CSV output path")
    parser.add_argument(
        "--xlsx-out",
        default="data/LWS_Layer1_Restructuring_Review.xlsx",
        help="XLSX output path",
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="Base preview URL used for new_draft_url links",
    )
    args = parser.parse_args()

    snapshot = load_snapshot(args.snapshot_dir)
    rules = load_mapping_rules(args.rules)
    pages, tracker_rows = map_snapshot_to_content(snapshot, rules)
    csv_file = export_tracker_csv(tracker_rows, args.csv_out, base_url=args.base_url)
    xlsx_file = export_tracker_xlsx(
        tracker_rows, pages, args.xlsx_out, base_url=args.base_url, rules=rules
    )
    print(f"Exported {len(tracker_rows)} tracker rows to {csv_file}" + (f" and {xlsx_file}" if xlsx_file else ""))


if __name__ == "__main__":
    main()

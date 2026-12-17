"""Streamlined per-legacy-section Layer 1 review workbook generator (v0.2.1).

Builds an uncluttered 6-column Excel/Google Sheets workbook organized by the major
categories of the original live LWS website so Jill and Charlotte can assign tabs
directly to team members:
- Tab 1: Overview (3-step guide, quick links, and Reviewer Assignment table)
- Tabs 2-10: One tab per major legacy LWS section (Career Advising, Well-Being,
  New Learners, Financial Guidance, Research & Policies, Interest Groups,
  News & Events, About Us, Homepage & Other)

Design principles:
- Only 6 scannable columns per section tab:
    1. Current Page (Click for Live MUN)       — chevron-separated clickable path
    2. Proposed New Location (Click to Preview) — chevron-separated clickable path
    3. Decision (dropdown)
    4. Suggested New Location
    5. Reviewer Notes
    6. Page ID (muted reference ID for automation)
- Zero exposed raw URLs: both path columns use short clickable =HYPERLINK() labels.
- Sort-safe hierarchy: every nested row carries its parent folder prefix
  (e.g., "Phase 3 › CaRMS Documents › Personal Letter") so sorting preserves grouping.
- Clean title (no "v2 Draft" suffix) for sharing; prior Drive versions are archived
  with timestamps rather than version labels on the active sheet.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from scripts.common import LWS_ROOT_URL

DEFAULT_BASE_URL = "https://weldon-bonnell.github.io/lws-website-redesign"
DEFAULT_PROCESS_DOC_URL = (
    "https://docs.google.com/document/d/15BKe6A_NszJpp5qeIcFnGRNzKeB2z1-Qy3FXI6yYjf4/edit"
)
CHEVRON = " \u203a "  # " › "

PRIMARY_LEGACY_SECTIONS = [
    "Career Advising",
    "Well-Being",
    "New Learners",
    "Financial Guidance",
    "Research & Policies",
    "Interest Groups",
    "News & Events",
    "About Us",
]
HOMEPAGE_TAB_NAME = "Homepage & Other"

# Colours matching MUN Brand & Faculty of Medicine palette
SLATE_HDR = PatternFill("solid", fgColor="374151")
FOM_BLUE_HDR = PatternFill("solid", fgColor="307FE2")
CLARET_HDR = PatternFill("solid", fgColor="862633")
MUTED_HDR = PatternFill("solid", fgColor="6B7280")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
SOFT_BLUE_FILL = PatternFill("solid", fgColor="EFF6FF")
WHITE_FILL = PatternFill("solid", fgColor="FFFFFF")

WHITE_BOLD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Arial", size=14, bold=True, color="FFFFFF")
SECTION_FONT = Font(name="Arial", size=11, bold=True, color="1F2937")
BODY_FONT = Font(name="Arial", size=10, color="1F2937")
MUTED_FONT = Font(name="Arial", size=9, color="6B7280")
LINK_FONT = Font(name="Arial", size=10, color="1D4ED8", underline="single")
WRAP_TOP = Alignment(wrap_text=True, vertical="top")
NOWRAP_TOP = Alignment(wrap_text=False, vertical="top")
CENTER_TOP = Alignment(horizontal="center", vertical="top", wrap_text=True)

THIN_BORDER = Border(
    left=Side(style="thin", color="E5E7EB"),
    right=Side(style="thin", color="E5E7EB"),
    top=Side(style="thin", color="E5E7EB"),
    bottom=Side(style="thin", color="E5E7EB"),
)


def _hyperlink_formula(url: str, label: str) -> str:
    """Create an Excel & Google Sheets compatible =HYPERLINK() formula with short text."""
    safe_url = url.replace('"', '""').strip()
    safe_label = label.replace('"', '""').strip()
    return f'=HYPERLINK("{safe_url}", "{safe_label}")'


def _full_draft_url(row: dict[str, Any], base_url: str) -> str:
    existing = (row.get("new_draft_url") or "").strip()
    if existing.startswith(("http://", "https://")):
        return existing
    path = (row.get("new_draft_path") or "/").strip()
    return base_url.rstrip("/") + "/" + path.lstrip("/") if path != "/" else base_url.rstrip("/") + "/"


def _build_current_tab_and_label(row: dict[str, Any]) -> tuple[str, str, int]:
    """Return (tab_name, chevron_path_label, sort_rank) for a legacy tracker row.

    On a dedicated section tab (e.g., Career Advising), omits the redundant
    section prefix so child pages read cleanly as "Phase 2 › Career Exploration".
    """
    bc = (row.get("legacy_breadcrumb") or "").strip()
    status = (row.get("layer1_status") or "").strip()
    title = (row.get("legacy_title") or "").strip()

    if "Homepage Element" in status:
        clean_name = title.replace("(Homepage Element)", "").strip()
        return (HOMEPAGE_TAB_NAME, f"LWS Homepage{CHEVRON}{clean_name}", 1)

    parts = [p.strip() for p in bc.split(">") if p.strip()]
    if parts and parts[0] == "Learner Well-Being and Success":
        parts = parts[1:]

    if not parts:
        return (HOMEPAGE_TAB_NAME, "LWS Homepage", 0)

    top_sec = parts[0]
    if top_sec in PRIMARY_LEGACY_SECTIONS:
        if len(parts) == 1:
            return (top_sec, f"{top_sec} (Landing Page)", 0)
        # Drop redundant section name since the tab itself is that section
        return (top_sec, CHEVRON.join(parts[1:]), 1)

    # Standalone legacy pages under Homepage & Other
    return (HOMEPAGE_TAB_NAME, CHEVRON.join(parts), 2)


def _build_proposed_path_label(row: dict[str, Any]) -> str:
    """Build a single chevron-separated proposed path (Theme › Topic › Page)."""
    status = (row.get("layer1_status") or "").strip()
    theme = (row.get("proposed_theme") or "").strip()
    topic = (row.get("proposed_topic") or "").strip()
    title = (row.get("legacy_title") or "").strip()
    level = int(row.get("sidebar_level") or 4)

    if level == 1 or theme == "LWS Home":
        return "LWS Home"

    parts: list[str] = []
    if theme:
        parts.append(theme)
    if level >= 3 and topic and topic.lower() != theme.lower():
        parts.append(topic)

    if level >= 4 and title:
        clean_title = title.replace("(Homepage Element)", "").strip()
        if not parts or clean_title.lower() != parts[-1].lower():
            parts.append(clean_title)
    elif level == 3 and not topic and title:
        parts.append(title)

    label = CHEVRON.join(parts) if parts else (title or "Draft Page")
    if status == "Duplicate Menu Link":
        label += " (merged duplicate link)"
    elif status == "External Sidebar Pointer":
        label += " (external link)"
    return label


def export_streamlined_review_xlsx(
    tracker_rows: list[dict[str, Any]],
    output_path: Path | str,
    base_url: str = DEFAULT_BASE_URL,
    process_doc_url: str = DEFAULT_PROCESS_DOC_URL,
) -> Path:
    """Export the streamlined 6-column per-legacy-section Layer 1 review workbook (.xlsx)."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in tracker_rows:
        status = (row.get("layer1_status") or "").strip()
        # Skip synthetic new Theme/Topic hub rows that have no legacy page counterpart
        if status == "New Theme/Topic Hub":
            continue

        tab_name, current_label, sort_rank = _build_current_tab_and_label(row)
        old_url = (row.get("old_live_url") or "").strip() or LWS_ROOT_URL
        new_url = _full_draft_url(row, base_url)
        proposed_label = _build_proposed_path_label(row)

        grouped[tab_name].append(
            {
                "page_id": row.get("page_id", ""),
                "sort_rank": sort_rank,
                "current_label": current_label,
                "old_url": old_url,
                "proposed_theme": row.get("proposed_theme", ""),
                "proposed_label": proposed_label,
                "new_url": new_url,
                "decision": row.get("layer1_review_decision", ""),
                "suggested_move": row.get("layer1_suggested_move", ""),
                "notes": row.get("layer1_reviewer_notes", ""),
            }
        )

    ordered_tabs = [t for t in PRIMARY_LEGACY_SECTIONS if grouped.get(t)]
    if grouped.get(HOMEPAGE_TAB_NAME):
        ordered_tabs.append(HOMEPAGE_TAB_NAME)

    wb = openpyxl.Workbook()

    # ── Tab 1: Overview & Assignment Tracker ───────────────────────────────
    ws_ov = wb.active
    ws_ov.title = "Overview"
    ws_ov.views.sheetView[0].showGridLines = True

    ws_ov.merge_cells("A1:E1")
    ws_ov["A1"] = "LWS Website Redesign — Layer 1 Page-by-Page Review"
    ws_ov["A1"].fill = CLARET_HDR
    ws_ov["A1"].font = TITLE_FONT
    ws_ov["A1"].alignment = Alignment(vertical="center", indent=1)
    ws_ov.row_dimensions[1].height = 30

    instructions = [
        ("How to use this workbook:", True),
        ("1. Each tab below represents one major section of our current live LWS website so reviewers only look at their assigned pages.", False),
        ("2. Click any blue path in the Current Page or Proposed New Location columns to open the live MUN page or the draft preview side-by-side.", False),
        ("3. Choose a Decision from the dropdown (Approve Placement, Move Elsewhere, Retire / Remove, or Needs Discussion) and add brief notes if needed.", False),
    ]
    for offset, (text, is_bold) in enumerate(instructions, start=3):
        ws_ov.merge_cells(f"A{offset}:E{offset}")
        cell = ws_ov[f"A{offset}"]
        cell.value = text
        cell.font = SECTION_FONT if is_bold else BODY_FONT
        cell.alignment = WRAP_TOP
        ws_ov.row_dimensions[offset].height = 20

    ws_ov["A8"] = "Helpful Links:"
    ws_ov["A8"].font = SECTION_FONT
    ws_ov["B8"] = _hyperlink_formula(base_url.rstrip("/") + "/", "Open Live Draft Website Preview")
    ws_ov["B8"].font = LINK_FONT
    ws_ov["C8"] = _hyperlink_formula(process_doc_url, "Open Detailed Process Plan")
    ws_ov["C8"].font = LINK_FONT
    ws_ov.row_dimensions[8].height = 22

    ov_headers = [
        "Original Website Category (Tab)",
        "Pages to Review",
        "Proposed New Theme(s)",
        "Assigned Reviewer",
        "Review Status",
    ]
    hdr_row = 10
    ws_ov.row_dimensions[hdr_row].height = 24
    for col_idx, text in enumerate(ov_headers, start=1):
        c = ws_ov.cell(hdr_row, col_idx, text)
        c.fill = FOM_BLUE_HDR
        c.font = WHITE_BOLD
        c.alignment = Alignment(vertical="center", wrap_text=True)
        c.border = THIN_BORDER

    for idx, tab_name in enumerate(ordered_tabs, start=hdr_row + 1):
        entries = grouped[tab_name]
        themes = sorted({e["proposed_theme"] for e in entries if e["proposed_theme"]})
        ws_ov.cell(idx, 1, tab_name).font = Font(name="Arial", size=10, bold=True, color="1F2937")
        c_cnt = ws_ov.cell(idx, 2, len(entries))
        c_cnt.alignment = CENTER_TOP
        c_cnt.font = BODY_FONT
        ws_ov.cell(idx, 3, ", ".join(themes)).font = BODY_FONT
        ws_ov.cell(idx, 4, "").font = BODY_FONT
        ws_ov.cell(idx, 5, "Not Started").font = BODY_FONT
        ws_ov.row_dimensions[idx].height = 22
        row_fill = ZEBRA_FILL if idx % 2 == 1 else WHITE_FILL
        for col_i in range(1, 6):
            cell = ws_ov.cell(idx, col_i)
            cell.fill = row_fill
            cell.border = THIN_BORDER
            if col_i != 2:
                cell.alignment = WRAP_TOP

    tot_row = hdr_row + len(ordered_tabs) + 1
    ws_ov.cell(tot_row, 1, "Total Pages / Elements Mapped").font = SECTION_FONT
    c_tot = ws_ov.cell(tot_row, 2, f"=SUM(B{hdr_row + 1}:B{tot_row - 1})")
    c_tot.font = SECTION_FONT
    c_tot.alignment = CENTER_TOP
    for col_i in range(1, 6):
        ws_ov.cell(tot_row, col_i).fill = SOFT_BLUE_FILL
        ws_ov.cell(tot_row, col_i).border = THIN_BORDER

    dv_ov_status = DataValidation(type="list", formula1='"Not Started,In Progress,Complete"', allow_blank=True)
    ws_ov.add_data_validation(dv_ov_status)
    dv_ov_status.add(f"E{hdr_row + 1}:E{tot_row - 1}")

    for col_i, width in enumerate([30, 16, 44, 24, 18], start=1):
        ws_ov.column_dimensions[get_column_letter(col_i)].width = width

    # ── Tabs 2..N: Ultra-Scannable 6-Column Layout Per Original Section ────
    sec_headers = [
        ("Current Page (Click for Live MUN)", SLATE_HDR, 46),
        ("Proposed New Location (Click to Preview)", FOM_BLUE_HDR, 50),
        ("Decision", CLARET_HDR, 20),
        ("Suggested New Location", CLARET_HDR, 28),
        ("Reviewer Notes", CLARET_HDR, 34),
        ("Page ID", MUTED_HDR, 11),
    ]

    for tab_name in ordered_tabs:
        ws = wb.create_sheet(title=tab_name[:31])
        ws.freeze_panes = "A2"
        ws.row_dimensions[1].height = 28

        for col_idx, (title, fill, width) in enumerate(sec_headers, start=1):
            cell = ws.cell(1, col_idx, title)
            cell.fill = fill
            cell.font = WHITE_BOLD
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = THIN_BORDER
            ws.column_dimensions[get_column_letter(col_idx)].width = width

        entries = sorted(
            grouped[tab_name],
            key=lambda e: (e["sort_rank"], e["current_label"].lower()),
        )
        # Auto-size Columns A & B to fit the longest chevron path on one clean line (no wrapping)
        max_cur_len = max([len(sec_headers[0][0])] + [len(e["current_label"]) for e in entries])
        max_new_len = max([len(sec_headers[1][0])] + [len(e["proposed_label"]) for e in entries])
        ws.column_dimensions["A"].width = max(34, min(115, int(max_cur_len * 1.08) + 4))
        ws.column_dimensions["B"].width = max(38, min(125, int(max_new_len * 1.08) + 4))

        for r_idx, entry in enumerate(entries, start=2):
            row_fill = ZEBRA_FILL if r_idx % 2 == 1 else WHITE_FILL
            ws.row_dimensions[r_idx].height = 22

            vals = [
                _hyperlink_formula(entry["old_url"], entry["current_label"]),
                _hyperlink_formula(entry["new_url"], entry["proposed_label"]),
                entry["decision"],
                entry["suggested_move"],
                entry["notes"],
                entry["page_id"],
            ]
            for c_idx, val in enumerate(vals, start=1):
                cell = ws.cell(r_idx, c_idx, val)
                cell.fill = row_fill
                cell.border = THIN_BORDER
                if c_idx in (1, 2):
                    cell.alignment = NOWRAP_TOP
                    cell.font = LINK_FONT
                elif c_idx == 6:
                    cell.alignment = CENTER_TOP
                    cell.font = MUTED_FONT
                else:
                    cell.alignment = WRAP_TOP
                    cell.font = BODY_FONT

        last_row = max(2, len(entries) + 1)
        ws.auto_filter.ref = f"A1:F{last_row}"

        dv_decision = DataValidation(
            type="list",
            formula1='"Approve Placement,Move Elsewhere,Retire / Remove,Needs Discussion"',
            allow_blank=True,
        )
        ws.add_data_validation(dv_decision)
        dv_decision.add(f"C2:C{last_row}")

    wb.save(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Export streamlined 6-column Layer 1 review workbook.")
    parser.add_argument("--tracker-csv", default="data/site_map_tracker.csv", help="Input site_map_tracker.csv")
    parser.add_argument("--out-xlsx", default="data/LWS_Layer1_Page_Mapping.xlsx", help="Output streamlined .xlsx file")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Hosted draft site base URL")
    parser.add_argument("--process-doc-url", default=DEFAULT_PROCESS_DOC_URL, help="Google Doc URL for process plan")
    args = parser.parse_args()

    with Path(args.tracker_csv).open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    out = export_streamlined_review_xlsx(
        rows,
        args.out_xlsx,
        base_url=args.base_url,
        process_doc_url=args.process_doc_url,
    )
    wb = openpyxl.load_workbook(out)
    print(f"Exported {out} with {len(wb.sheetnames)} tabs: {wb.sheetnames}")


if __name__ == "__main__":
    main()

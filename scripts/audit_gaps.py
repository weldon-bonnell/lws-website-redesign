"""Internal MarComm Section 6 coverage gap auditor for Layer 1.5 (v0.2.0).

Scans active v0.2 Topic pages (plus their retained Level 4 children and folded
accordion content) against data/marcomm_gap_checklist.json and inserts clearly
marked [LWS TO CONFIRM: Missing content — ...] placeholders under natural,
learner-friendly public headings without rendering raw MarComm questions verbatim.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

DEFAULT_GAP_CHECKLIST_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "marcomm_gap_checklist.json"
)


def load_gap_checklist(checklist_path: Path | str = DEFAULT_GAP_CHECKLIST_PATH) -> dict[str, Any]:
    """Load the internal MarComm Section 6 coverage checklist."""
    return json.loads(Path(checklist_path).read_text(encoding="utf-8"))


def _extract_page_text(page: dict[str, Any]) -> str:
    """Extract lowercase plain text from a page's active HTML/prose/accordion blocks."""
    chunks = [page.get("title", "")]
    for block in page.get("blocks", []):
        btype = block.get("type")
        if btype in {"legacy_html", "prose"}:
            chunks.append(block.get("heading", ""))
            soup = BeautifulSoup(block.get("html", ""), "html.parser")
            chunks.append(soup.get_text(" ", strip=True))
        elif btype == "accordion_group":
            chunks.append(block.get("heading", ""))
            for item in block.get("items", []):
                chunks.append(item.get("title", ""))
                soup = BeautifulSoup(item.get("html", ""), "html.parser")
                chunks.append(soup.get_text(" ", strip=True))
    return " ".join(chunks).lower()


def _resolve_target_page(
    item: dict[str, Any],
    active_pages: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Locate the target page even if its parent Theme was renamed (e.g. Community -> Learner Life)."""
    target_path = item.get("target_path", "")
    for p in active_pages:
        if p["new_draft_path"] == target_path:
            return p
    topic_slug = item.get("topic_slug", "")
    if topic_slug:
        for p in active_pages:
            if p["sidebar_level"] == 3 and p["slug"] == topic_slug:
                return p
    return None


def run_gap_audit(
    active_pages: list[dict[str, Any]],
    checklist: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run internal MarComm gap audit and insert [LWS TO CONFIRM] placeholders onto missing topics."""
    checklist = checklist or load_gap_checklist()

    # Pre-index combined text per active page + its retained Level 4 children
    children_by_parent: dict[str, list[dict[str, Any]]] = {}
    for p in active_pages:
        parent = p.get("parent_path")
        if parent:
            children_by_parent.setdefault(parent, []).append(p)

    # Clear any prior gap_placeholder blocks so re-runs stay idempotent
    for p in active_pages:
        p["blocks"] = [b for b in p.get("blocks", []) if b.get("type") != "gap_placeholder"]

    findings: list[dict[str, Any]] = []
    covered_count = 0
    missing_count = 0

    for item in checklist.get("items", []):
        target_page = _resolve_target_page(item, active_pages)
        if target_page is None:
            continue

        # Combine text of the Topic page and all retained Level 4 child pages beneath it
        combined_text = _extract_page_text(target_page)
        for child in children_by_parent.get(target_page["new_draft_path"], []):
            combined_text += " " + _extract_page_text(child)

        keywords = [kw.lower() for kw in item.get("detection_keywords", [])]
        min_matches = int(item.get("min_matches", 2))
        matched = [kw for kw in keywords if kw in combined_text]

        is_covered = len(matched) >= min_matches
        status = "Covered" if is_covered else "Missing"

        if is_covered:
            covered_count += 1
        else:
            missing_count += 1
            target_page["blocks"].append(
                {
                    "type": "gap_placeholder",
                    "gap_id": item["gap_id"],
                    "heading": item["natural_heading"],
                    "audience_scope": item.get("audience_scope", "General"),
                    "placeholder_text": item["placeholder_prompt"],
                }
            )

        findings.append(
            {
                "gap_id": item["gap_id"],
                "theme": target_page["proposed_theme"],
                "topic": target_page["proposed_topic"],
                "target_path": target_page["new_draft_path"],
                "natural_heading": item["natural_heading"],
                "audience_scope": item.get("audience_scope", "General"),
                "status": status,
                "matched_keywords": matched,
                "placeholder_prompt": item["placeholder_prompt"],
            }
        )

    return {
        "source": checklist.get("source", "Master Specification v1.6 — Section 6"),
        "total_checks": len(findings),
        "covered_count": covered_count,
        "missing_count": missing_count,
        "findings": findings,
    }


def write_gap_report(
    gap_summary: dict[str, Any],
    report_path: Path | str = Path("data/layer1_5_gap_report.md"),
) -> Path:
    """Write a readable Markdown audit report for Theme owners heading into Layer 3."""
    out = Path(report_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Layer 1.5 Internal MarComm Coverage Gap Audit Report (`v0.2`)",
        "",
        f"**Source Checklist:** {gap_summary['source']}  ",
        f"**Total Coverage Checks:** {gap_summary['total_checks']} "
        f"(**{gap_summary['covered_count']}** Covered · **{gap_summary['missing_count']}** Missing / Needs Confirmation)",
        "",
        "> **Note:** Raw MarComm learner questions are used strictly as an internal audit checklist and are **never** published verbatim as public page headings. Missing items below have been inserted onto their target draft pages as `[LWS TO CONFIRM: Missing content — ...]` placeholders for Layer 3 Theme owners.",
        "",
        "| Gap ID | Theme | Topic | Status | Audience Scope | Public Section Heading | Action / Placeholder |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for f in gap_summary["findings"]:
        action = (
            f"Matched: `{', '.join(f['matched_keywords'])}`"
            if f["status"] == "Covered"
            else f["placeholder_prompt"]
        )
        lines.append(
            f"| `{f['gap_id']}` | {f['theme']} | {f['topic']} (`{f['target_path']}`) | "
            f"**{f['status']}** | {f['audience_scope']} | {f['natural_heading']} | {action} |"
        )

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out

"""Phase 1 — Layer 1.5 (v0.2) Collection Review & Right-Sizing engine (v0.2.0).

Applies approved Theme/Topic moves, confirmed Theme/Topic label updates,
single-level (+) accordion folding, parent merges, retired page archiving,
global internal link rewriting, and complete /data/redirect_map.csv generation
from /data/site_map_tracker.csv (or an exported Google Sheets .xlsx).
"""

from __future__ import annotations

import copy
import csv
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from scripts.common import (
    LWS_ROOT_URL,
    normalize_audience_scope,
    normalize_url,
    rel_lws_path,
    sanitize_slug,
)

DEFAULT_L15_CONFIG_PATH = Path(__file__).resolve().parent.parent / "data" / "layer1_5_config.json"

REDIRECT_MAP_COLUMNS = [
    "page_id",
    "legacy_title",
    "old_live_url",
    "disposition",
    "final_destination_path",
    "final_destination_url",
    "external_link_alert",
    "notes",
]


def load_layer1_5_config(config_path: Path | str = DEFAULT_L15_CONFIG_PATH) -> dict[str, Any]:
    """Load declarative Layer 1.5 right-sizing configuration."""
    return json.loads(Path(config_path).read_text(encoding="utf-8"))


def _draft_url_to_path(url_or_path: str) -> str:
    raw = (url_or_path or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://")):
        parsed = urlparse(raw)
        path = parsed.path or "/"
        frag = f"#{parsed.fragment}" if parsed.fragment else ""
    else:
        if "#" in raw:
            path, frag_part = raw.split("#", 1)
            frag = f"#{frag_part}"
        else:
            path, frag = raw, ""
    if not path.startswith("/"):
        path = "/" + path
    if not path.endswith("/"):
        path += "/"
    return path + frag


def load_tracker_decisions(tracker_path: Path | str) -> list[dict[str, Any]]:
    """Load tracker rows from either site_map_tracker.csv or Google Sheets .xlsx export."""
    path = Path(tracker_path)
    if path.suffix.lower() == ".xlsx":
        import openpyxl

        wb = openpyxl.load_workbook(path, data_only=True)
        sheet_name = (
            "Full Legacy Tracker (Old-New)"
            if "Full Legacy Tracker (Old-New)" in wb.sheetnames
            else wb.sheetnames[1] if len(wb.sheetnames) > 1 else wb.sheetnames[0]
        )
        ws = wb[sheet_name]
        header_map = {
            "Page ID": "page_id",
            "Legacy Title": "legacy_title",
            "Legacy Breadcrumb": "legacy_breadcrumb",
            "Old Live MUN URL": "old_live_url",
            "New Draft URL": "new_draft_url",
            "Proposed Theme": "proposed_theme",
            "Proposed Topic": "proposed_topic",
            "Sidebar Level (1-4)": "sidebar_level",
            "Audience Scope": "audience_scope",
            "Charlotte MASTER Ref": "charlotte_master_ref",
            "Layer 1 Status": "layer1_status",
            "Priority Flag": "priority_flag",
            "Layer 1 Review Decision": "layer1_review_decision",
            "Suggested Theme/Topic (if moving)": "layer1_suggested_move",
            "Reviewer Name & Notes": "layer1_reviewer_notes",
            "Layer 1.5 Decision": "layer1_5_decision",
            "Layer 1.5 Candidate Note": "layer1_5_candidate_note",
            "Final Redirect Target URL": "redirect_target_url",
        }
        raw_headers = [str(cell.value or "").strip() for cell in ws[1]]
        keys = [header_map.get(h, h) for h in raw_headers]
        rows: list[dict[str, Any]] = []
        for values in ws.iter_rows(min_row=2, values_only=True):
            if not any(v is not None and str(v).strip() for v in values):
                continue
            row = {k: ("" if v is None else str(v).strip()) for k, v in zip(keys, values)}
            row["new_draft_path"] = _draft_url_to_path(row.get("new_draft_url", ""))
            rows.append(row)
        return rows

    with path.open("r", encoding="utf-8", newline="") as fh:
        rows = []
        for raw_row in csv.DictReader(fh):
            cleaned = {k: (v or "").strip() for k, v in raw_row.items() if k is not None}
            cleaned["new_draft_path"] = _draft_url_to_path(
                cleaned.get("new_draft_path") or cleaned.get("new_draft_url", "")
            )
            rows.append(cleaned)
        return rows


def _flatten_nested_details(html_fragment: str) -> str:
    """Enforce FoM T4's single-level accordion rule by unwrapping any inner <details> tags."""
    if not html_fragment or "<details" not in html_fragment.lower():
        return html_fragment
    soup = BeautifulSoup(html_fragment, "html.parser")
    for det in soup.find_all("details"):
        wrapper = soup.new_tag("div", attrs={"class": "flattened-sub-detail"})
        summary = det.find("summary", recursive=False)
        if summary:
            heading = soup.new_tag("p")
            strong = soup.new_tag("strong")
            strong.string = summary.get_text(" ", strip=True)
            heading.append(strong)
            wrapper.append(heading)
            summary.decompose()
        for child in list(det.children):
            wrapper.append(child.extract())
        det.replace_with(wrapper)
    return str(soup)


def _parse_suggested_move(text: str) -> tuple[str | None, str | None]:
    """Parse 'Theme -> Topic' or 'Theme / Topic' strings from layer1_suggested_move."""
    raw = (text or "").strip()
    if not raw:
        return (None, None)
    for sep in ("->", "→", ">", "/"):
        if sep in raw:
            parts = [p.strip() for p in raw.split(sep, 1)]
            if len(parts) == 2 and parts[0] and parts[1]:
                return (parts[0], parts[1])
    return (None, raw)


def _normalize_decision(raw: str) -> str:
    val = (raw or "").strip().lower()
    if not val:
        return ""
    if "fold" in val or "accordion" in val:
        return "Fold into (+) Accordion"
    if "merge" in val:
        return "Merge into Parent Page"
    if "retire" in val or "redirect" in val or "delete" in val:
        return "Retire / Redirect"
    if "keep" in val:
        return "Keep as Level 3/4 Page"
    return raw.strip()


def _rewrite_html_links(html_text: str, link_map: dict[str, str]) -> str:
    """Rewrite internal legacy/v0.1 links to final v0.2 paths (including #acc-* anchors)."""
    if not html_text:
        return html_text
    soup = BeautifulSoup(html_text, "html.parser")
    changed = False
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.lower().startswith(("mailto:", "tel:", "#")):
            continue
        if href in link_map:
            a["href"] = link_map[href]
            changed = True
            continue
        if href.startswith(("http://", "https://")):
            norm = normalize_url(href)
            if norm in link_map:
                a["href"] = link_map[norm]
                changed = True
                continue
        path_only = _draft_url_to_path(href) if href.startswith("/") else ""
        if path_only and path_only in link_map:
            a["href"] = link_map[path_only]
            changed = True
    return str(soup) if changed else html_text


def apply_layer1_5_decisions(
    l1_pages: list[dict[str, Any]],
    tracker_rows: list[dict[str, Any]],
    config: dict[str, Any] | None = None,
    use_proposed_baseline: bool = False,
) -> dict[str, Any]:
    """Apply Layer 1 moves/renames and Layer 1.5 right-sizing decisions to produce v0.2 state."""
    config = config or load_layer1_5_config()
    guardrails = config.get("safety_guardrails", {})
    never_collapse = set(guardrails.get("never_collapse_paths", []))
    never_retire = set(guardrails.get("never_retire_paths", []))
    external_alerts: dict[str, str] = guardrails.get("external_link_alerts", {})
    proposed_baseline: dict[str, dict[str, str]] = config.get("proposed_baseline_decisions", {})
    default_aud_groups: dict[str, str] = config.get("default_accordion_group_by_audience", {})

    # Deep copy pages so Layer 1 inputs remain immutable
    pages: list[dict[str, Any]] = [copy.deepcopy(p) for p in l1_pages]
    page_by_id: dict[str, dict[str, Any]] = {p["page_id"]: p for p in pages}
    orig_path_by_id: dict[str, str] = {p["page_id"]: p["new_draft_path"] for p in pages}

    # Index tracker decisions by page_id (and keep duplicate rows separate)
    decision_by_id: dict[str, dict[str, Any]] = {}
    duplicate_tracker_rows: list[dict[str, Any]] = []
    for row in tracker_rows:
        pid = (row.get("page_id") or "").strip()
        if row.get("layer1_status") == "Duplicate Menu Link" or "(DUP)" in pid:
            duplicate_tracker_rows.append(copy.deepcopy(row))
        elif pid:
            decision_by_id[pid] = copy.deepcopy(row)

    warnings: list[str] = []

    # ------------------------------------------------------------------
    # 1. Apply confirmed Theme (Level 2) and Topic (Level 3) label renames
    # ------------------------------------------------------------------
    theme_title_rename: dict[str, str] = dict(config.get("confirmed_theme_labels", {}))
    topic_title_rename: dict[tuple[str, str], str] = {}
    for key, new_val in config.get("confirmed_topic_labels", {}).items():
        if "->" in key:
            t_old, top_old = [x.strip() for x in key.split("->", 1)]
            topic_title_rename[(t_old, top_old)] = new_val

    for p in pages:
        row = decision_by_id.get(p["page_id"])
        if not row:
            continue
        if p["sidebar_level"] == 2:
            new_theme = (row.get("proposed_theme") or "").strip()
            if new_theme and new_theme != p["title"]:
                theme_title_rename[p["title"]] = new_theme
        elif p["sidebar_level"] == 3:
            new_topic = (row.get("proposed_topic") or "").strip()
            if new_topic and new_topic != p["title"]:
                topic_title_rename[(p["proposed_theme"], p["title"])] = new_topic

    # Map old Theme/Topic names -> updated titles & URL-safe slugs
    theme_slug_by_title: dict[str, str] = {}
    topic_path_by_pair: dict[tuple[str, str], str] = {}
    topic_path_by_topic_lower: dict[str, str] = {}
    old_to_new_topic_path: dict[str, str] = {}

    for p in pages:
        if p["sidebar_level"] == 2:
            old_title = p["title"]
            new_title = theme_title_rename.get(old_title, old_title)
            new_slug = sanitize_slug(new_title)
            old_path = p["new_draft_path"]
            new_path = f"/{new_slug}/"
            p["title"] = new_title
            p["slug"] = new_slug
            p["proposed_theme"] = new_title
            p["proposed_topic"] = new_title
            p["new_draft_path"] = new_path
            if new_title != old_title:
                p["working_alt"] = ""
            theme_slug_by_title[new_title] = new_slug
            old_to_new_topic_path[old_path] = new_path

    for p in pages:
        if p["sidebar_level"] == 3:
            old_theme = p["proposed_theme"]
            old_topic = p["title"]
            new_theme = theme_title_rename.get(old_theme, old_theme)
            new_topic = topic_title_rename.get((old_theme, old_topic), old_topic)
            t_slug = theme_slug_by_title.get(new_theme, sanitize_slug(new_theme))
            top_slug = sanitize_slug(new_topic)
            old_path = p["new_draft_path"]
            new_path = f"/{t_slug}/{top_slug}/"
            p["title"] = new_topic
            p["slug"] = top_slug
            p["proposed_theme"] = new_theme
            p["proposed_topic"] = new_topic
            p["parent_path"] = f"/{t_slug}/"
            p["new_draft_path"] = new_path
            if new_topic != old_topic:
                p["working_alt"] = ""
            topic_path_by_pair[(new_theme.lower(), new_topic.lower())] = new_path
            topic_path_by_topic_lower[new_topic.lower()] = new_path
            old_to_new_topic_path[old_path] = new_path

    # ------------------------------------------------------------------
    # 2. Apply approved Theme/Topic moves & Audience Scope edits on Level 4 pages
    # ------------------------------------------------------------------
    used_paths: set[str] = {p["new_draft_path"] for p in pages if p["sidebar_level"] <= 3}
    for p in pages:
        row = decision_by_id.get(p["page_id"], {})
        if row.get("audience_scope"):
            scope, note = normalize_audience_scope(row["audience_scope"])
            p["metadata"]["audience_scope"] = scope
            if note:
                p["metadata"]["audience_note"] = note

        if p["sidebar_level"] != 4:
            continue

        cur_theme = theme_title_rename.get(p["proposed_theme"], p["proposed_theme"])
        cur_topic = topic_title_rename.get((p["proposed_theme"], p["proposed_topic"]), p["proposed_topic"])

        review_dec = (row.get("layer1_review_decision") or "").strip().lower()
        suggested_move = (row.get("layer1_suggested_move") or "").strip()

        target_theme = cur_theme
        target_topic = cur_topic

        if "move" in review_dec and suggested_move:
            mv_theme, mv_topic = _parse_suggested_move(suggested_move)
            if mv_theme:
                target_theme = theme_title_rename.get(mv_theme, mv_theme)
            if mv_topic:
                target_topic = topic_title_rename.get((mv_theme or cur_theme, mv_topic), mv_topic)
        else:
            # Also honour direct edits to proposed_theme / proposed_topic columns in CSV
            csv_theme = (row.get("proposed_theme") or "").strip()
            csv_topic = (row.get("proposed_topic") or "").strip()
            if csv_theme and csv_theme != p["proposed_theme"]:
                target_theme = theme_title_rename.get(csv_theme, csv_theme)
            if csv_topic and csv_topic != p["proposed_topic"]:
                target_topic = topic_title_rename.get((csv_theme or cur_theme, csv_topic), csv_topic)

        parent_path = topic_path_by_pair.get((target_theme.lower(), target_topic.lower()))
        if not parent_path:
            parent_path = topic_path_by_topic_lower.get(target_topic.lower())
        if not parent_path:
            # Fallback to current parent if move target could not be matched
            parent_path = topic_path_by_pair.get((cur_theme.lower(), cur_topic.lower()), p["parent_path"])
            warnings.append(
                f"{p['page_id']} ({p['title']}): Could not resolve move target "
                f"'{target_theme} -> {target_topic}'; kept under {parent_path}."
            )
        else:
            # Sync exact canonical theme/topic casing from parent Level 3 page
            parent_obj = next((x for x in pages if x["new_draft_path"] == parent_path), None)
            if parent_obj:
                target_theme = parent_obj["proposed_theme"]
                target_topic = parent_obj["proposed_topic"]

        leaf_slug = sanitize_slug(p["slug"] or p["title"]) or "page"
        candidate_path = f"{parent_path}{leaf_slug}/"
        if candidate_path in used_paths:
            idx = 2
            while f"{parent_path}{leaf_slug}-{idx}/" in used_paths:
                idx += 1
            candidate_path = f"{parent_path}{leaf_slug}-{idx}/"
        used_paths.add(candidate_path)

        p["proposed_theme"] = target_theme
        p["proposed_topic"] = target_topic
        p["parent_path"] = parent_path
        p["slug"] = candidate_path.strip("/").rsplit("/", 1)[-1]
        p["new_draft_path"] = candidate_path

    # Build lookup by current post-move path
    by_path: dict[str, dict[str, Any]] = {p["new_draft_path"]: p for p in pages}

    # ------------------------------------------------------------------
    # 3. Execute Layer 1.5 Dispositions (Keep / Fold / Merge / Retire)
    # ------------------------------------------------------------------
    active_pages: list[dict[str, Any]] = []
    retired_pages: list[dict[str, Any]] = []
    final_dest_by_page_id: dict[str, str] = {}
    disposition_by_page_id: dict[str, str] = {}
    applied_decision_by_page_id: dict[str, str] = {}

    # Temporary map to collect accordion groups & merged prose per parent page_id
    accordions_by_parent: dict[str, dict[str, list[dict[str, Any]]]] = {}
    merged_prose_by_parent: dict[str, list[dict[str, Any]]] = {}

    for p in pages:
        pid = p["page_id"]
        orig_l1_path = orig_path_by_id[pid]
        row = decision_by_id.get(pid, {})
        explicit_dec = _normalize_decision(row.get("layer1_5_decision", ""))

        baseline_entry = proposed_baseline.get(orig_l1_path, {})
        if explicit_dec:
            dec = explicit_dec
        elif use_proposed_baseline and baseline_entry.get("decision"):
            dec = _normalize_decision(baseline_entry["decision"])
        else:
            dec = "Keep as Level 3/4 Page"

        # Safety guardrails (never collapse or retire urgent/distress or Mistreatment!)
        is_protected_collapse = orig_l1_path in never_collapse or p["new_draft_path"] in never_collapse
        is_protected_retire = orig_l1_path in never_retire or p["new_draft_path"] in never_retire

        if dec == "Fold into (+) Accordion" and is_protected_collapse:
            warnings.append(
                f"SAFETY GUARDRAIL: Blocked folding {pid} ({p['title']}) into a collapsed accordion; "
                "kept uncollapsed as a dedicated page."
            )
            dec = "Keep as Level 3/4 Page"
        elif dec == "Retire / Redirect" and is_protected_retire:
            warnings.append(
                f"SAFETY GUARDRAIL: Blocked retiring {pid} ({p['title']}); "
                "kept active as a dedicated page."
            )
            dec = "Keep as Level 3/4 Page"
        elif p["sidebar_level"] <= 2 and dec != "Keep as Level 3/4 Page":
            warnings.append(
                f"{pid} ({p['title']}): Level {p['sidebar_level']} hubs cannot be folded/retired; kept active."
            )
            dec = "Keep as Level 3/4 Page"

        applied_decision_by_page_id[pid] = dec

        if dec == "Keep as Level 3/4 Page":
            active_pages.append(p)
            final_dest_by_page_id[pid] = p["new_draft_path"]
            disposition_by_page_id[pid] = "Kept (Moved/Renamed)" if p["new_draft_path"] != orig_l1_path else "Kept"
            continue

        parent = by_path.get(p["parent_path"] or "/")
        if dec == "Fold into (+) Accordion" and parent is not None:
            scope = p["metadata"].get("audience_scope", "General")
            # Determine static group heading: audience bucket for specialized scopes unless explicitly configured
            configured_group = baseline_entry.get("accordion_group", "")
            if scope in default_aud_groups and not configured_group:
                group_heading = default_aud_groups[scope]
            elif configured_group:
                group_heading = configured_group
            else:
                group_heading = f"{parent['title']} Resources"

            item_id = sanitize_slug(p["slug"] or p["title"]) or sanitize_slug(pid)
            raw_html = "".join(
                b.get("html", "") for b in p.get("blocks", []) if b.get("type") in {"legacy_html", "prose"}
            )
            clean_html = _flatten_nested_details(raw_html)
            accordions_by_parent.setdefault(parent["page_id"], {}).setdefault(group_heading, []).append(
                {
                    "id": item_id,
                    "title": p["title"],
                    "audience_scope": scope,
                    "legacy_page_id": pid,
                    "old_live_url": p["legacy"].get("old_live_url", ""),
                    "legacy_breadcrumb": p["legacy"].get("legacy_breadcrumb", ""),
                    "priority_flag": p["metadata"].get("priority_flag", "Low"),
                    "html": clean_html,
                }
            )
            dest_path = f"{parent['new_draft_path']}#acc-{item_id}"
            final_dest_by_page_id[pid] = dest_path
            disposition_by_page_id[pid] = "Folded into (+) Accordion"
            p["metadata"]["layer1_5_decision"] = dec
            p["metadata"]["redirect_target_path"] = dest_path
            retired_pages.append(p)

        elif dec == "Merge into Parent Page" and parent is not None:
            sec_id = sanitize_slug(p["slug"] or p["title"]) or sanitize_slug(pid)
            raw_html = "".join(
                b.get("html", "") for b in p.get("blocks", []) if b.get("type") in {"legacy_html", "prose"}
            )
            merged_prose_by_parent.setdefault(parent["page_id"], []).append(
                {
                    "type": "prose",
                    "id": f"sec-{sec_id}",
                    "heading": p["title"],
                    "audience_scope": p["metadata"].get("audience_scope", "General"),
                    "legacy_page_id": pid,
                    "old_live_url": p["legacy"].get("old_live_url", ""),
                    "html": raw_html,
                }
            )
            dest_path = f"{parent['new_draft_path']}#sec-{sec_id}"
            final_dest_by_page_id[pid] = dest_path
            disposition_by_page_id[pid] = "Merged into Parent Page"
            p["metadata"]["layer1_5_decision"] = dec
            p["metadata"]["redirect_target_path"] = dest_path
            retired_pages.append(p)

        else:
            # Retire / Redirect
            explicit_redir = (row.get("redirect_target_url") or "").strip()
            if explicit_redir:
                dest_path = _draft_url_to_path(explicit_redir)
                # Map renamed theme/topic prefix if needed
                dest_path = old_to_new_topic_path.get(dest_path, dest_path)
            elif baseline_entry.get("redirect_target_path"):
                base_redir = baseline_entry["redirect_target_path"]
                dest_path = old_to_new_topic_path.get(base_redir, base_redir)
            else:
                dest_path = parent["new_draft_path"] if parent else "/"

            final_dest_by_page_id[pid] = dest_path
            disposition_by_page_id[pid] = "Retired / Redirected"
            p["metadata"]["layer1_5_decision"] = "Retire / Redirect"
            p["metadata"]["redirect_target_path"] = dest_path
            retired_pages.append(p)

    # Attach folded accordion_groups, merged prose blocks, and lateral cross_links onto active parents
    active_paths = {p["new_draft_path"] for p in active_pages}
    parents_with_active_children = {p["parent_path"] for p in active_pages if p.get("parent_path")}
    cross_links_cfg: dict[str, list[dict[str, str]]] = config.get("cross_links_by_topic", {})

    for p in active_pages:
        pid = p["page_id"]
        orig_l1_path = orig_path_by_id[pid]
        p["is_hub"] = p["new_draft_path"] in parents_with_active_children or p["sidebar_level"] <= 2
        p["metadata"]["layer1_5_decision"] = applied_decision_by_page_id.get(pid, "Keep as Level 3/4 Page")

        # Append merged static prose blocks
        for prose_block in merged_prose_by_parent.get(pid, []):
            p["blocks"].append(prose_block)

        # Append grouped single-level (+) accordion blocks
        groups = accordions_by_parent.get(pid, {})
        for group_heading, items in groups.items():
            # Keep deterministic order by title
            items_sorted = sorted(items, key=lambda x: x["title"].lower())
            scopes = {it["audience_scope"] for it in items_sorted}
            group_scope = next(iter(scopes)) if len(scopes) == 1 else "All / Multi-Campus"
            p["blocks"].append(
                {
                    "type": "accordion_group",
                    "heading": group_heading,
                    "audience_scope": group_scope,
                    "items": items_sorted,
                }
            )

        # Append lateral mobile-first cross-links configured for this Topic
        raw_cl = cross_links_cfg.get(orig_l1_path, [])
        if raw_cl:
            resolved_cl = []
            for cl in raw_cl:
                mapped_target = old_to_new_topic_path.get(cl["target_path"], cl["target_path"])
                if mapped_target in active_paths and mapped_target != p["new_draft_path"]:
                    resolved_cl.append({"label": cl["label"], "target_path": mapped_target})
            if resolved_cl:
                p["blocks"].append({"type": "cross_links", "items": resolved_cl})

    # ------------------------------------------------------------------
    # 4. Build Global Link Rewrite Map & Rewrite All Active Internal Links
    # ------------------------------------------------------------------
    link_map: dict[str, str] = {}
    for p in pages:
        pid = p["page_id"]
        dest = final_dest_by_page_id[pid]
        orig_l1 = orig_path_by_id[pid]
        cur_p = p["new_draft_path"]
        link_map[orig_l1] = dest
        link_map[cur_p] = dest
        old_live = (p.get("legacy") or {}).get("old_live_url", "")
        if old_live and old_live.startswith(LWS_ROOT_URL):
            link_map[normalize_url(old_live)] = dest

    for p in active_pages:
        for block in p.get("blocks", []):
            btype = block.get("type")
            if btype in {"legacy_html", "prose"} and block.get("html"):
                block["html"] = _rewrite_html_links(block["html"], link_map)
            elif btype == "accordion_group":
                for item in block.get("items", []):
                    if item.get("html"):
                        item["html"] = _rewrite_html_links(item["html"], link_map)

    # ------------------------------------------------------------------
    # 5. Build Complete Redirect Map & Updated Tracker Rows
    # ------------------------------------------------------------------
    redirect_rows: list[dict[str, Any]] = []
    updated_tracker_rows: list[dict[str, Any]] = []

    for p in pages:
        pid = p["page_id"]
        orig_row = decision_by_id.get(pid, {})
        dest_path = final_dest_by_page_id[pid]
        disp = disposition_by_page_id[pid]
        old_live = (p.get("legacy") or {}).get("old_live_url", "")
        rel_old = rel_lws_path(old_live) if old_live.startswith(LWS_ROOT_URL) else ""
        alert = external_alerts.get(rel_old, "")

        if old_live:
            redirect_rows.append(
                {
                    "page_id": pid,
                    "legacy_title": p["legacy"].get("legacy_title") or p["title"],
                    "old_live_url": old_live,
                    "disposition": disp,
                    "final_destination_path": dest_path,
                    "external_link_alert": alert,
                    "notes": orig_row.get("layer1_reviewer_notes", "") or p["metadata"].get("layer1_5_candidate_note", ""),
                }
            )

        updated_tracker_rows.append(
            {
                "page_id": pid,
                "legacy_title": p["legacy"].get("legacy_title") or p["title"],
                "legacy_breadcrumb": p["legacy"].get("legacy_breadcrumb") or "(New Layer 1 Hub)",
                "old_live_url": old_live,
                "new_draft_path": dest_path,
                "proposed_theme": p["proposed_theme"],
                "proposed_topic": p["proposed_topic"],
                "sidebar_level": p["sidebar_level"],
                "audience_scope": p["metadata"]["audience_scope"],
                "charlotte_master_ref": p["metadata"].get("charlotte_master_ref", ""),
                "layer1_status": p["metadata"].get("layer1_status", ""),
                "priority_flag": p["metadata"].get("priority_flag", "Low"),
                "layer1_review_decision": orig_row.get("layer1_review_decision", ""),
                "layer1_suggested_move": orig_row.get("layer1_suggested_move", ""),
                "layer1_reviewer_notes": orig_row.get("layer1_reviewer_notes", ""),
                "layer1_5_decision": applied_decision_by_page_id.get(pid, ""),
                "layer1_5_candidate_note": p["metadata"].get("layer1_5_candidate_note", ""),
                "redirect_target_url": dest_path if disp != "Kept" else orig_row.get("redirect_target_url", ""),
            }
        )

    for dup in duplicate_tracker_rows:
        old_live = dup.get("old_live_url", "")
        dest_path = link_map.get(normalize_url(old_live), dup.get("new_draft_path", "/")) if old_live else dup.get("new_draft_path", "/")
        redirect_rows.append(
            {
                "page_id": dup.get("page_id", ""),
                "legacy_title": dup.get("legacy_title", ""),
                "old_live_url": old_live,
                "disposition": "Duplicate Menu Link",
                "final_destination_path": dest_path,
                "external_link_alert": "",
                "notes": "Duplicate legacy sidebar pointer; canonical page imported once.",
            }
        )
        dup["new_draft_path"] = dest_path
        dup["redirect_target_url"] = dest_path
        updated_tracker_rows.append(dup)

    return {
        "active_pages": active_pages,
        "retired_pages": retired_pages,
        "redirect_rows": redirect_rows,
        "updated_tracker_rows": updated_tracker_rows,
        "warnings": warnings,
        "link_map": link_map,
    }


def write_retired_archive(
    retired_pages: list[dict[str, Any]],
    retired_dir: Path | str = Path("content/retired"),
) -> Path:
    """Archive retired/folded/merged page JSONs into /content/retired/ for safe rollback."""
    out = Path(retired_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: set[Path] = set()
    for page in retired_pages:
        fname = f"{page['page_id'].lower()}__{sanitize_slug(page['slug'] or page['title'])}.json"
        dest = out / fname
        payload = json.dumps(page, indent=2, ensure_ascii=False) + "\n"
        if not dest.exists() or dest.read_text(encoding="utf-8") != payload:
            dest.write_text(payload, encoding="utf-8")
        written.add(dest.resolve())
    for existing in list(out.glob("*.json")):
        if existing.resolve() not in written:
            existing.unlink()
    return out


def export_redirect_map_csv(
    redirect_rows: list[dict[str, Any]],
    csv_path: Path | str = Path("data/redirect_map.csv"),
    base_url: str = "http://localhost:8000",
) -> Path:
    """Write /data/redirect_map.csv mapping every legacy URL to its v0.2 destination."""
    out = Path(csv_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    clean_base = (base_url or "").rstrip("/")

    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=REDIRECT_MAP_COLUMNS)
        writer.writeheader()
        for row in redirect_rows:
            dest_path = row["final_destination_path"]
            dest_url = f"{clean_base}{dest_path}" if clean_base and dest_path.startswith("/") else dest_path
            writer.writerow(
                {
                    "page_id": row["page_id"],
                    "legacy_title": row["legacy_title"],
                    "old_live_url": row["old_live_url"],
                    "disposition": row["disposition"],
                    "final_destination_path": dest_path,
                    "final_destination_url": dest_url,
                    "external_link_alert": row.get("external_link_alert", ""),
                    "notes": row.get("notes", ""),
                }
            )
    return out

"""Layer 1 pure 1-to-1 relocation mapper (v0.1.0).

Maps every unique scraped legacy LWS page 1-to-1 into the merged 5-Theme /
19-Topic strawman under /content/pages/ while enforcing FoM T4's 4-level
maximum depth, URL-safe slugs, Audience Scope metadata, and exact duplicate
sidebar menu deduplication.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from scripts.common import (
    LWS_ROOT_URL,
    is_in_lws_subtree,
    normalize_audience_scope,
    normalize_url,
    rel_lws_path,
    sanitize_slug,
)
from scripts.scrape_legacy import load_snapshot

DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "data" / "layer1_mapping_rules.json"


def load_mapping_rules(rules_path: Path | str = DEFAULT_RULES_PATH) -> dict[str, Any]:
    """Load declarative Layer 1 relocation rules from JSON."""
    return json.loads(Path(rules_path).read_text(encoding="utf-8"))


def _theme_and_topic_lookup(rules: dict[str, Any]) -> tuple[dict[str, dict], dict[tuple[str, str], dict]]:
    themes_by_title: dict[str, dict] = {}
    topics_by_pair: dict[tuple[str, str], dict] = {}
    for theme in rules["themes"]:
        themes_by_title[theme["title"]] = theme
        for topic in theme["topics"]:
            topics_by_pair[(theme["title"], topic["title"])] = {
                **topic,
                "theme_slug": theme["slug"],
                "theme_title": theme["title"],
            }
    return themes_by_title, topics_by_pair


def _build_scaffold_pages(rules: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Create the canonical Level 1 Home, 5 Level 2 Themes, and 19 Level 3 Topics."""
    pages: dict[str, dict[str, Any]] = {}

    pages["/"] = {
        "page_id": "",
        "title": "Learner Well-Being and Success",
        "slug": "",
        "new_draft_path": "/",
        "sidebar_level": 1,
        "parent_path": None,
        "nav_order": 0,
        "proposed_theme": "LWS Home",
        "proposed_topic": "LWS Home",
        "working_alt": "",
        "is_hub": True,
        "is_relocated_legacy": False,
        "legacy": {
            "legacy_title": "Learner Well-Being and Success",
            "legacy_breadcrumb": "Learner Well-Being and Success",
            "old_live_url": LWS_ROOT_URL,
            "duplicate_menu_paths": [],
            "snapshot_file": "",
        },
        "metadata": {
            "audience_scope": "General",
            "audience_note": "",
            "charlotte_master_ref": "Homepage",
            "layer1_status": "New Theme/Topic Hub",
            "priority_flag": "Low",
            "layer1_5_candidate_note": "Short intro + Uncollapsed Urgent Callout + Priority Actions + Mobile Theme Directory",
        },
        "blocks": [],
    }

    for theme in rules["themes"]:
        t_path = f"/{theme['slug']}/"
        pages[t_path] = {
            "page_id": "",
            "title": theme["title"],
            "slug": theme["slug"],
            "new_draft_path": t_path,
            "sidebar_level": 2,
            "parent_path": "/",
            "nav_order": theme["nav_order"],
            "proposed_theme": theme["title"],
            "proposed_topic": theme["title"],
            "working_alt": theme.get("working_alt", ""),
            "is_hub": True,
            "is_relocated_legacy": False,
            "legacy": {
                "legacy_title": "",
                "legacy_breadcrumb": "",
                "old_live_url": "",
                "duplicate_menu_paths": [],
                "snapshot_file": "",
            },
            "metadata": {
                "audience_scope": "General",
                "audience_note": "",
                "charlotte_master_ref": f"Theme: {theme['title']}",
                "layer1_status": "New Theme/Topic Hub",
                "priority_flag": theme.get("priority_flag", "Low"),
                "layer1_5_candidate_note": "Theme Hub — Intro + Mobile-first child navigation",
            },
            "blocks": [],
        }

        for topic in theme["topics"]:
            top_path = f"/{theme['slug']}/{topic['slug']}/"
            pages[top_path] = {
                "page_id": "",
                "title": topic["title"],
                "slug": topic["slug"],
                "new_draft_path": top_path,
                "sidebar_level": 3,
                "parent_path": t_path,
                "nav_order": topic["nav_order"],
                "proposed_theme": theme["title"],
                "proposed_topic": topic["title"],
                "working_alt": topic.get("working_alt", ""),
                "is_hub": True,
                "is_relocated_legacy": False,
                "legacy": {
                    "legacy_title": "",
                    "legacy_breadcrumb": "",
                    "old_live_url": "",
                    "duplicate_menu_paths": [],
                    "snapshot_file": "",
                },
                "metadata": {
                    "audience_scope": "General",
                    "audience_note": "",
                    "charlotte_master_ref": f"{theme['title']} -> {topic['title']}",
                    "layer1_status": "New Theme/Topic Hub",
                    "priority_flag": topic.get("priority_flag", "Low"),
                    "layer1_5_candidate_note": topic.get("gap_checklist", ""),
                },
                "blocks": [],
            }

    return pages


def _extract_homepage_elements(root_page: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Extract real Resource Guide, List of Acronyms, and Contact snippets from live Homepage HTML."""
    body_html = root_page.get("body_html", "")
    soup = BeautifulSoup(body_html, "html.parser")
    elements: dict[str, dict[str, str]] = {}

    # 1. LWS Resource Guide link & surrounding description
    for a in soup.find_all("a", href=True):
        text = a.get_text(" ", strip=True)
        href = a["href"]
        if "resource guide" in text.lower() or "resource guide" in href.lower():
            desc_parts = [f'<p><a href="{html_lib.escape(href)}">{html_lib.escape(text or "LWS Resource Guide")}</a></p>']
            parent = a.find_parent(["h1", "h2", "h3", "h4", "p"])
            if parent:
                nxt = parent.find_next_sibling("p")
                if nxt and "resource" in nxt.get_text(" ", strip=True).lower():
                    desc_parts.append(str(nxt))
            elements["lws_resource_guide"] = {
                "old_live_url": href,
                "html": "\n".join(desc_parts),
            }
            break

    # 2. List of Acronyms link
    for a in soup.find_all("a", href=True):
        text = a.get_text(" ", strip=True)
        href = a["href"]
        if "acronym" in text.lower():
            elements["list_of_acronyms"] = {
                "old_live_url": href,
                "html": f'<p><a href="{html_lib.escape(href)}">{html_lib.escape(text)}</a></p>',
            }
            break

    # 3. Office Contact Block from Homepage
    contact_chunks = []
    for p in soup.find_all("p"):
        txt = p.get_text(" ", strip=True)
        if any(k in txt.lower() for k in ("m2m115", "office hours", "864-6333", "lws@mun.ca")):
            contact_chunks.append(str(p))
    if contact_chunks:
        elements["homepage_contact"] = {
            "old_live_url": root_page.get("old_live_url", LWS_ROOT_URL),
            "html": "\n".join(contact_chunks),
        }

    return elements


def _resolve_fallback_destination(
    rel_path: str,
    title: str,
    rules: dict[str, Any],
    topics_by_pair: dict[tuple[str, str], dict],
) -> dict[str, Any]:
    """Assign an auto-discovered unmapped legacy page safely to Level 4 under its nearest parent."""
    chosen_theme = "About"
    chosen_topic = "Mission"
    for fb in rules.get("prefix_fallbacks", []):
        if rel_path.startswith(fb["prefix"]):
            chosen_theme = fb["theme"]
            chosen_topic = fb["topic"]
            break

    topic_info = topics_by_pair[(chosen_theme, chosen_topic)]
    leaf_raw = rel_path.strip("/").rsplit("/", 1)[-1] or title
    slug = sanitize_slug(leaf_raw) or sanitize_slug(title) or "page"
    target_path = f"/{topic_info['theme_slug']}/{topic_info['slug']}/{slug}/"
    return {
        "target_path": target_path,
        "theme": chosen_theme,
        "topic": chosen_topic,
        "level": 4,
        "audience_scope": "General",
        "charlotte_ref": "Auto-Discovered (Verify Placement)",
        "priority_flag": "Low",
        "l1_5_note": "Auto-discovered during live crawl; confirm Theme/Topic placement in Layer 1.",
        "layer1_status": "Needs Triage (Auto-Discovered)",
    }


def _ensure_unique_l4_path(base_path: str, pages: dict[str, dict[str, Any]]) -> str:
    """Avoid accidental slug collisions when flattening deep legacy folders to Level 4."""
    if base_path not in pages:
        return base_path
    stem = base_path.rstrip("/")
    idx = 2
    while f"{stem}-{idx}/" in pages:
        idx += 1
    return f"{stem}-{idx}/"


def _rewrite_internal_lws_links(body_html: str, old_to_new_path: dict[str, str]) -> str:
    """Rewrite internal LWS HTML links to relocated draft paths while preserving external/PDF/mailto links."""
    if not body_html:
        return body_html
    soup = BeautifulSoup(body_html, "html.parser")
    changed = False
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.lower().startswith(("mailto:", "tel:", "#")):
            continue
        norm = normalize_url(href)
        if norm in old_to_new_path:
            a["href"] = old_to_new_path[norm]
            changed = True
    return str(soup) if changed else body_html


def map_snapshot_to_content(
    snapshot: dict[str, Any],
    rules: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map scraped LWS snapshot 1-to-1 into Level 1–4 pages and tracker rows."""
    rules = rules or load_mapping_rules()
    _, topics_by_pair = _theme_and_topic_lookup(rules)
    pages_by_path = _build_scaffold_pages(rules)

    exact_rules: dict[str, dict[str, Any]] = rules.get("exact_rel_path_rules", {})
    external_rules: dict[str, dict[str, Any]] = rules.get("external_sidebar_rules", {})

    old_to_new_path: dict[str, str] = {}
    duplicate_records: list[dict[str, Any]] = []
    l4_order_counter = 100

    # Locate root homepage for Homepage Element extraction (Resource Guide, Acronyms, Contact)
    root_snapshot_page = next(
        (p for p in snapshot.get("pages", []) if rel_lws_path(p["old_live_url"]) == ""),
        None,
    )
    hp_elements = _extract_homepage_elements(root_snapshot_page) if root_snapshot_page else {}

    # 1. Relocate every crawled legacy LWS page 1-to-1
    for snap_page in snapshot.get("pages", []):
        old_url = normalize_url(snap_page["old_live_url"])
        rel_path = rel_lws_path(old_url)

        rule = exact_rules.get(rel_path)
        if rule is None:
            rule = _resolve_fallback_destination(
                rel_path, snap_page["legacy_title"], rules, topics_by_pair
            )
            l1_status = rule["layer1_status"]
        else:
            l1_status = "Relocated 1-to-1"

        target_path = rule["target_path"]
        target_level = int(rule["level"])
        if target_level > 4:
            raise ValueError(f"T4 violation: target_level {target_level} > 4 for {old_url}")

        scope, audience_note = normalize_audience_scope(rule.get("audience_scope", "General"))
        sidebar_occ = list(snap_page.get("sidebar_occurrences", []))
        canonical_menu_path = (
            min(sidebar_occ, key=len) if sidebar_occ else snap_page.get("legacy_breadcrumb", "")
        )
        duplicate_menu_paths = [p for p in sidebar_occ if p != canonical_menu_path]

        if target_path in pages_by_path and target_level <= 3:
            # Attach real legacy content directly onto this Level 1/2/3 page
            dest = pages_by_path[target_path]
            dest["is_relocated_legacy"] = True
            dest["legacy"] = {
                "legacy_title": snap_page["legacy_title"],
                "legacy_breadcrumb": snap_page["legacy_breadcrumb"],
                "old_live_url": old_url,
                "duplicate_menu_paths": duplicate_menu_paths,
                "snapshot_file": snap_page.get("snapshot_file", ""),
            }
            dest["metadata"]["audience_scope"] = scope
            dest["metadata"]["audience_note"] = audience_note
            dest["metadata"]["charlotte_master_ref"] = rule.get(
                "charlotte_ref", dest["metadata"]["charlotte_master_ref"]
            )
            dest["metadata"]["layer1_status"] = l1_status
            if rule.get("priority_flag") and rule["priority_flag"] != "Low":
                dest["metadata"]["priority_flag"] = rule["priority_flag"]
            dest["metadata"]["layer1_5_candidate_note"] = rule.get(
                "l1_5_note", dest["metadata"]["layer1_5_candidate_note"]
            )
            dest["blocks"] = [
                {
                    "type": "legacy_html",
                    "html": snap_page.get("body_html", ""),
                }
            ]
        else:
            # Create a Level 4 subpage under its assigned Level 3 Topic
            topic_info = topics_by_pair[(rule["theme"], rule["topic"])]
            parent_path = f"/{topic_info['theme_slug']}/{topic_info['slug']}/"
            if not target_path.startswith(parent_path):
                leaf_slug = sanitize_slug(snap_page["legacy_title"]) or "page"
                target_path = f"{parent_path}{leaf_slug}/"
            target_path = _ensure_unique_l4_path(target_path, pages_by_path)
            slug = target_path.strip("/").rsplit("/", 1)[-1]
            l4_order_counter += 1

            pages_by_path[target_path] = {
                "page_id": "",
                "title": snap_page["legacy_title"],
                "slug": slug,
                "new_draft_path": target_path,
                "sidebar_level": 4,
                "parent_path": parent_path,
                "nav_order": l4_order_counter,
                "proposed_theme": rule["theme"],
                "proposed_topic": rule["topic"],
                "working_alt": "",
                "is_hub": False,
                "is_relocated_legacy": True,
                "legacy": {
                    "legacy_title": snap_page["legacy_title"],
                    "legacy_breadcrumb": snap_page["legacy_breadcrumb"],
                    "old_live_url": old_url,
                    "duplicate_menu_paths": duplicate_menu_paths,
                    "snapshot_file": snap_page.get("snapshot_file", ""),
                },
                "metadata": {
                    "audience_scope": scope,
                    "audience_note": audience_note,
                    "charlotte_master_ref": rule.get("charlotte_ref", ""),
                    "layer1_status": l1_status,
                    "priority_flag": rule.get("priority_flag", "Low"),
                    "layer1_5_candidate_note": rule.get("l1_5_note", ""),
                },
                "blocks": [
                    {
                        "type": "legacy_html",
                        "html": snap_page.get("body_html", ""),
                    }
                ],
            }

        old_to_new_path[old_url] = target_path

        for dup_path in duplicate_menu_paths:
            duplicate_records.append(
                {
                    "legacy_title": snap_page["legacy_title"],
                    "legacy_breadcrumb": f"Learner Well-Being and Success > {dup_path}",
                    "old_live_url": old_url,
                    "new_draft_path": target_path,
                    "proposed_theme": rule["theme"],
                    "proposed_topic": rule["topic"],
                    "sidebar_level": pages_by_path[target_path]["sidebar_level"],
                    "audience_scope": scope,
                    "charlotte_master_ref": rule.get("charlotte_ref", ""),
                    "layer1_status": "Duplicate Menu Link",
                    "priority_flag": "Low",
                    "layer1_5_candidate_note": "Duplicate legacy sidebar pointer — remove in Layer 1.5; canonical page imported once.",
                }
            )

    # 2. Preserve External Sidebar Pointers (e.g., Mentorship, Mistreatment, Events calendars) without crawling outside LWS
    for ext in snapshot.get("external_sidebar_pointers", []):
        ext_url = normalize_url(ext["url"])
        ext_rule = external_rules.get(ext_url)
        if not ext_rule:
            continue
        target_path = ext_rule["target_path"]
        scope, audience_note = normalize_audience_scope(ext_rule.get("audience_scope", "General"))
        ext_breadcrumb = f"Learner Well-Being and Success > {ext['menu_path']}"
        ext_stub_html = (
            "<div class='external-pointer-note'>"
            "<p><strong>Legacy External / Cross-Unit Sidebar Pointer:</strong> "
            "On the current live LWS website, this sidebar menu item links directly to a page outside the LWS subtree "
            "(preserved without crawling outside LWS per Phase 1 guardrails).</p>"
            f"<p>Live destination: <a href='{html_lib.escape(ext_url)}' target='_blank' rel='noopener'>"
            f"{html_lib.escape(ext_url)}</a></p>"
            "</div>"
        )

        if target_path in pages_by_path and int(ext_rule["level"]) <= 3:
            dest = pages_by_path[target_path]
            if not dest["is_relocated_legacy"]:
                dest["is_relocated_legacy"] = True
                dest["legacy"] = {
                    "legacy_title": ext["title"],
                    "legacy_breadcrumb": ext_breadcrumb,
                    "old_live_url": ext_url,
                    "duplicate_menu_paths": [],
                    "snapshot_file": "",
                }
                dest["metadata"]["audience_scope"] = scope
                dest["metadata"]["audience_note"] = audience_note
                dest["metadata"]["charlotte_master_ref"] = ext_rule.get("charlotte_ref", "")
                dest["metadata"]["layer1_status"] = "External Sidebar Pointer"
                dest["metadata"]["priority_flag"] = ext_rule.get("priority_flag", "Low")
                dest["metadata"]["layer1_5_candidate_note"] = ext_rule.get("l1_5_note", "")
                dest["blocks"] = [{"type": "legacy_html", "html": ext_stub_html}]
        else:
            topic_info = topics_by_pair[(ext_rule["theme"], ext_rule["topic"])]
            parent_path = f"/{topic_info['theme_slug']}/{topic_info['slug']}/"
            target_path = _ensure_unique_l4_path(target_path, pages_by_path)
            slug = target_path.strip("/").rsplit("/", 1)[-1]
            l4_order_counter += 1
            pages_by_path[target_path] = {
                "page_id": "",
                "title": ext_rule.get("title") or ext["title"],
                "slug": slug,
                "new_draft_path": target_path,
                "sidebar_level": 4,
                "parent_path": parent_path,
                "nav_order": l4_order_counter,
                "proposed_theme": ext_rule["theme"],
                "proposed_topic": ext_rule["topic"],
                "working_alt": "",
                "is_hub": False,
                "is_relocated_legacy": True,
                "legacy": {
                    "legacy_title": ext["title"],
                    "legacy_breadcrumb": ext_breadcrumb,
                    "old_live_url": ext_url,
                    "duplicate_menu_paths": [],
                    "snapshot_file": "",
                },
                "metadata": {
                    "audience_scope": scope,
                    "audience_note": audience_note,
                    "charlotte_master_ref": ext_rule.get("charlotte_ref", ""),
                    "layer1_status": "External Sidebar Pointer",
                    "priority_flag": ext_rule.get("priority_flag", "Low"),
                    "layer1_5_candidate_note": ext_rule.get("l1_5_note", ""),
                },
                "blocks": [{"type": "legacy_html", "html": ext_stub_html}],
            }

    # 3. Populate Homepage Elements relocated to Level 3 About pages (LWS Resource Guide, List of Acronyms, Contact)
    homepage_element_targets = [
        (
            "lws_resource_guide",
            "/about/lws-resource-guide/",
            "LWS Resource Guide (Homepage Element)",
            "All / Multi-Campus",
            "About -> LWS Resource Guide (L3)",
            "P-10",
            "Confirm standalone Level 3 page under About (cross-link from Events / Academic Supports)",
        ),
        (
            "list_of_acronyms",
            "/about/list-of-acronyms/",
            "List of Acronyms (Homepage Element)",
            "General",
            "About -> List of Acronyms (L3)",
            "P-10",
            "Audit currency; confirm standalone Level 3 page vs. accordion under About / Get Ready",
        ),
        (
            "homepage_contact",
            "/about/contact/",
            "Office Contact Block (Homepage Element)",
            "NL",
            "About -> Contact (Say It Once)",
            "Low",
            "Centralize NL & PEI contact details, office hours, and LWS Bookings in About -> Contact",
        ),
    ]
    for key, path, legacy_label, raw_scope, charlotte_ref, prio, l15_note in homepage_element_targets:
        if key in hp_elements and path in pages_by_path:
            dest = pages_by_path[path]
            if not dest["is_relocated_legacy"]:
                scope, note = normalize_audience_scope(raw_scope)
                dest["is_relocated_legacy"] = True
                dest["legacy"] = {
                    "legacy_title": legacy_label,
                    "legacy_breadcrumb": f"Learner Well-Being and Success > {legacy_label}",
                    "old_live_url": hp_elements[key]["old_live_url"],
                    "duplicate_menu_paths": [],
                    "snapshot_file": root_snapshot_page.get("snapshot_file", "") if root_snapshot_page else "",
                }
                dest["metadata"]["audience_scope"] = scope
                dest["metadata"]["audience_note"] = note
                dest["metadata"]["charlotte_master_ref"] = charlotte_ref
                dest["metadata"]["layer1_status"] = "Homepage Element"
                dest["metadata"]["priority_flag"] = prio
                dest["metadata"]["layer1_5_candidate_note"] = l15_note
                dest["blocks"] = [{"type": "legacy_html", "html": hp_elements[key]["html"]}]

    # 4. Rewrite internal LWS HTML links inside relocated body_html to point to relocated draft paths
    for page in pages_by_path.values():
        for block in page.get("blocks", []):
            if block.get("type") == "legacy_html" and block.get("html"):
                block["html"] = _rewrite_internal_lws_links(block["html"], old_to_new_path)

    # 5. Deterministic tree sort (Level 1 -> Theme order -> Topic order -> Level 4 alphabetical)
    theme_order = {t["title"]: t["nav_order"] for t in rules["themes"]}
    topic_order = {
        (t["title"], top["title"]): top["nav_order"]
        for t in rules["themes"]
        for top in t["topics"]
    }

    def sort_key(p: dict[str, Any]) -> tuple:
        if p["sidebar_level"] == 1:
            return (0, 0, 0, "")
        return (
            theme_order.get(p["proposed_theme"], 99),
            0 if p["sidebar_level"] == 2 else topic_order.get((p["proposed_theme"], p["proposed_topic"]), 99),
            p["sidebar_level"],
            p["title"].lower(),
        )

    ordered_pages = sorted(pages_by_path.values(), key=sort_key)

    # Assign sequential LWS-01.. IDs
    pad = 3 if len(ordered_pages) >= 100 else 2
    path_to_page_id: dict[str, str] = {}
    for idx, page in enumerate(ordered_pages, start=1):
        page_id = f"LWS-{idx:0{pad}d}"
        page["page_id"] = page_id
        path_to_page_id[page["new_draft_path"]] = page_id

    # Mark is_hub accurately based on whether a page has children
    parents_with_children = {p["parent_path"] for p in ordered_pages if p["parent_path"]}
    for page in ordered_pages:
        page["is_hub"] = page["new_draft_path"] in parents_with_children or page["sidebar_level"] <= 2

    # Build complete tracker rows (all canonical pages + duplicate menu link rows)
    tracker_rows: list[dict[str, Any]] = []
    for page in ordered_pages:
        tracker_rows.append(
            {
                "page_id": page["page_id"],
                "legacy_title": page["legacy"]["legacy_title"] or page["title"],
                "legacy_breadcrumb": page["legacy"]["legacy_breadcrumb"] or "(New Layer 1 Hub)",
                "old_live_url": page["legacy"]["old_live_url"],
                "new_draft_path": page["new_draft_path"],
                "proposed_theme": page["proposed_theme"],
                "proposed_topic": page["proposed_topic"],
                "sidebar_level": page["sidebar_level"],
                "audience_scope": page["metadata"]["audience_scope"],
                "charlotte_master_ref": page["metadata"]["charlotte_master_ref"],
                "layer1_status": page["metadata"]["layer1_status"],
                "priority_flag": page["metadata"]["priority_flag"],
                "layer1_5_candidate_note": page["metadata"]["layer1_5_candidate_note"],
            }
        )

    for dup in duplicate_records:
        canonical_id = path_to_page_id.get(dup["new_draft_path"], "")
        tracker_rows.append(
            {
                "page_id": f"{canonical_id} (DUP)",
                **dup,
            }
        )

    return ordered_pages, tracker_rows


def _is_icloud_conflict_copy(path: Path) -> bool:
    """Return True if path looks like a macOS/iCloud duplicate conflict file (e.g. 'foo 2.json')."""
    stem = path.stem
    if " " not in stem:
        return False
    tail = stem.rsplit(" ", 1)[-1]
    return tail.isdigit()


def write_content_files(pages: list[dict[str, Any]], content_dir: Path | str = Path("content/pages")) -> None:
    """Write structured JSON page files mirroring the 4-level URL hierarchy.

    Overwrites in place when unchanged/updated and deletes only obsolete files
    (plus any macOS iCloud '* 2.json' conflict copies) to avoid filesystem sync churn.
    """
    base = Path(content_dir)
    base.mkdir(parents=True, exist_ok=True)

    written_paths: set[Path] = set()
    for page in pages:
        rel = page["new_draft_path"].strip("/")
        if not rel:
            file_path = base / "index.json"
        elif page["sidebar_level"] <= 3:
            file_path = base / rel / "index.json"
        else:
            file_path = base / f"{rel}.json"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(page, indent=2, ensure_ascii=False) + "\n"
        if not file_path.exists() or file_path.read_text(encoding="utf-8") != payload:
            file_path.write_text(payload, encoding="utf-8")
        written_paths.add(file_path.resolve())

    for existing in sorted(base.rglob("*.json"), reverse=True):
        if existing.resolve() not in written_paths or _is_icloud_conflict_copy(existing):
            existing.unlink()

    # Remove empty obsolete directories cleanly
    for d in sorted((p for p in base.rglob("*") if p.is_dir()), reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass


def load_content_files(content_dir: Path | str = Path("content/pages")) -> list[dict[str, Any]]:
    """Read all structured content JSON files sorted by page_id (ignoring iCloud conflict copies)."""
    base = Path(content_dir)
    pages = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(base.rglob("*.json"))
        if not _is_icloud_conflict_copy(p)
    ]
    pages.sort(key=lambda x: x["page_id"])
    return pages


def main() -> None:
    parser = argparse.ArgumentParser(description="Map legacy_snapshot/ 1-to-1 into /content/pages/.")
    parser.add_argument("--snapshot-dir", default="legacy_snapshot", help="Snapshot directory")
    parser.add_argument("--rules", default=str(DEFAULT_RULES_PATH), help="Mapping rules JSON")
    parser.add_argument("--content-dir", default="content/pages", help="Output content directory")
    args = parser.parse_args()

    snapshot = load_snapshot(args.snapshot_dir)
    rules = load_mapping_rules(args.rules)
    pages, tracker_rows = map_snapshot_to_content(snapshot, rules)
    write_content_files(pages, args.content_dir)

    dup_count = sum(1 for r in tracker_rows if r["layer1_status"] == "Duplicate Menu Link")
    triage_count = sum(1 for p in pages if p["metadata"]["layer1_status"] == "Needs Triage (Auto-Discovered)")
    print(
        f"Mapped {len(pages)} canonical pages into {args.content_dir}/ "
        f"({dup_count} duplicate menu links deduplicated, {triage_count} auto-discovered triage pages)."
    )


if __name__ == "__main__":
    main()

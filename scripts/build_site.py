"""Wireframe-plain Layer 1 static HTML draft site builder (v0.1.0).

Compiles /content/pages/ into a clean, mobile-first, view-only HTML preview in /dist/
with:
- <meta name="robots" content="noindex, nofollow"> + /dist/robots.txt
- Persistent top banner: LAYER 1 STRUCTURE PREVIEW — 1-to-1 Content Relocation Only
- Automatic breadcrumbs (Levels 1-4)
- Accessible collapsible mobile-friendly sidebar (max 4 levels)
- 100% mobile-first in-page child navigation on every parent hub
- Relocated page metadata bar (Page ID, Legacy Breadcrumb, Audience Scope,
  Priority Flag, and clickable link to the original live MUN page)
"""

from __future__ import annotations

import argparse
import html as html_lib
import posixpath
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from scripts.map_layer1 import (
    DEFAULT_RULES_PATH,
    load_content_files,
    load_mapping_rules,
    map_snapshot_to_content,
)
from scripts.scrape_legacy import load_snapshot

LAYER1_CSS = """/* LWS Layer 1 Wireframe-Plain Preview Stylesheet (v0.1.0) */
:root {
  --bg: #ffffff;
  --surface: #f7f7f8;
  --surface-alt: #f0f1f3;
  --border: #d2d6dc;
  --text: #1c1f23;
  --text-muted: #4b5563;
  --accent: #862633;
  --accent-dark: #5e1a23;
  --link: #0b4f8c;
  --prio-bg: #fff4cc;
  --prio-border: #c58b00;
  --urgent-bg: #fdf2f4;
  --urgent-border: #862633;
  --radius: 4px;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

*, *::before, *::after { box-sizing: border-box; }

html { font-size: 16px; }
body {
  margin: 0;
  font-family: var(--font-sans);
  color: var(--text);
  background: var(--bg);
  line-height: 1.55;
}

:where(a, button, summary, [tabindex="0"]):focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

.visually-hidden:where(:not(:focus-within, :active)) {
  position: absolute !important;
  clip-path: inset(50%) !important;
  overflow: hidden !important;
  width: 1px !important;
  height: 1px !important;
  margin: -1px !important;
  padding: 0 !important;
  border: 0 !important;
  white-space: nowrap !important;
}

.skip-link {
  position: fixed;
  top: 0.5rem;
  left: 0.5rem;
  z-index: 1000;
  background: var(--text);
  color: #fff;
  padding: 0.5rem 0.9rem;
  border-radius: var(--radius);
  text-decoration: none;
  font-weight: 600;
}

/* Non-live Layer 1 Preview Ribbon */
.preview-banner {
  background: #231f20;
  color: #ffffff;
  font-size: 0.875rem;
  padding: 0.55rem 1rem;
  border-bottom: 3px solid var(--accent);
}
.preview-banner-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  align-items: center;
  justify-content: space-between;
}
.preview-banner strong { letter-spacing: 0.02em; }
.preview-banner a { color: #ffd9de; font-weight: 600; }

/* Simulated Minimal FoM Frame Header (No custom top tabs per T4 rules) */
.fom-frame-header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 0.75rem 1rem;
}
.fom-frame-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
}
.fom-unit-label {
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
}
.fom-site-brand {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--text);
  text-decoration: none;
}
.fom-frame-note {
  font-size: 0.78rem;
  color: var(--text-muted);
  font-family: var(--font-mono);
}

/* Breadcrumbs */
.breadcrumb-bar {
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  padding: 0.5rem 1rem;
  font-size: 0.875rem;
}
.breadcrumb-list {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0;
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.breadcrumb-list li + li::before {
  content: "/";
  color: var(--text-muted);
  margin-right: 0.35rem;
}
.breadcrumb-list a { color: var(--link); text-decoration: none; }
.breadcrumb-list a:hover { text-decoration: underline; }

/* Mobile Sidebar Toggle Bar */
.mobile-nav-bar {
  display: none;
  max-width: 1200px;
  margin: 0 auto;
  padding: 0.65rem 1rem 0;
}
.sidebar-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  min-block-size: 44px;
  padding: 0.5rem 0.9rem;
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  cursor: pointer;
}
.sidebar-toggle-btn:hover { background: var(--surface-alt); }

/* Main 2-Column Layout */
.layout-shell {
  max-width: 1200px;
  margin: 0 auto;
  padding: 1.25rem 1rem 2.5rem;
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 1.75rem;
  align-items: start;
}

/* LWS Sidebar (up to 4 levels) */
.lws-sidebar {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 0.9rem;
  font-size: 0.9rem;
}
.sidebar-heading {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  margin: 0 0 0.6rem;
  font-weight: 700;
}
.lws-sidebar ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
.lws-sidebar ul ul {
  margin-left: 0.8rem;
  padding-left: 0.6rem;
  border-left: 2px solid var(--border);
  margin-top: 0.2rem;
}
.lws-sidebar li { margin: 0.15rem 0; }
.lws-sidebar a {
  display: block;
  padding: 0.3rem 0.45rem;
  border-radius: var(--radius);
  color: var(--text);
  text-decoration: none;
  min-block-size: 32px;
}
.lws-sidebar a:hover { background: var(--surface-alt); text-decoration: underline; }
.lws-sidebar a[aria-current="page"] {
  background: #eceef2;
  border-left: 3px solid var(--accent);
  font-weight: 700;
  color: var(--accent-dark);
}
.sidebar-level-2 > a { font-weight: 700; }
.sidebar-level-3 > a { font-weight: 500; }
.sidebar-level-4 > a { font-size: 0.84rem; color: var(--text-muted); }

/* Main Content Area */
main { min-width: 0; }
.page-header { margin-bottom: 1rem; border-bottom: 2px solid var(--border); padding-bottom: 0.65rem; }
.page-header h1 { margin: 0 0 0.25rem; font-size: 1.75rem; line-height: 1.25; }
.working-alt-note {
  margin: 0.25rem 0 0;
  font-size: 0.875rem;
  color: var(--text-muted);
  font-style: italic;
}

/* Layer 1 Metadata Bar on Relocated Pages */
.l1-meta-bar {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: var(--radius);
  padding: 0.8rem 1rem;
  margin: 0 0 1.25rem;
  font-size: 0.875rem;
}
.l1-meta-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem 1.25rem;
  align-items: center;
  margin-bottom: 0.45rem;
}
.meta-pill {
  display: inline-block;
  padding: 0.15rem 0.5rem;
  border-radius: 3px;
  font-size: 0.78rem;
  font-weight: 600;
  border: 1px solid var(--border);
  background: #fff;
}
.meta-pill-id { font-family: var(--font-mono); background: #231f20; color: #fff; border-color: #231f20; }
.meta-pill-prio { background: var(--prio-bg); border-color: var(--prio-border); color: #5c3d00; }
.meta-pill-scope { background: #eef4fb; border-color: #9bbce0; color: #123c69; }
.l1-meta-row { margin: 0.25rem 0; color: var(--text-muted); }
.l1-meta-row strong { color: var(--text); }
.l1-meta-bar a { color: var(--link); word-break: break-word; }

/* Uncollapsed Urgent Callout (Homepage & Health and Well-Being) */
.urgent-callout {
  background: var(--urgent-bg);
  border: 2px solid var(--urgent-border);
  border-radius: var(--radius);
  padding: 0.9rem 1rem;
  margin: 0 0 1.25rem;
}
.urgent-callout h2 {
  margin: 0 0 0.35rem;
  font-size: 1.05rem;
  color: var(--accent-dark);
}
.urgent-callout p { margin: 0.25rem 0; }

/* Mobile-First In-Page Child Navigation */
.child-nav-section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1rem;
  margin: 0 0 1.5rem;
}
.child-nav-section h2 {
  margin: 0 0 0.65rem;
  font-size: 1.05rem;
}
.child-nav-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 0.65rem;
}
.child-nav-card {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  padding: 0.7rem 0.85rem;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  min-block-size: 48px;
}
.child-nav-card:hover {
  border-color: var(--accent);
  background: #fcfafb;
}
.child-nav-title {
  font-weight: 700;
  color: var(--link);
  text-decoration: none;
}
.child-nav-title:hover { text-decoration: underline; }
.child-nav-meta { font-size: 0.78rem; color: var(--text-muted); }

/* Relocated Legacy Content Block */
.legacy-content {
  padding-top: 0.25rem;
}
.legacy-content img {
  max-width: 100%;
  height: auto;
}
.legacy-content a { color: var(--link); }
.table-wrapper {
  overflow-x: auto;
  max-width: 100%;
  margin: 1rem 0;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.legacy-content table, .audit-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}
.legacy-content th, .legacy-content td, .audit-table th, .audit-table td {
  border: 1px solid var(--border);
  padding: 0.5rem 0.65rem;
  text-align: left;
  vertical-align: top;
}
.legacy-content th, .audit-table th { background: var(--surface); font-weight: 700; }

.hub-placeholder-note {
  background: var(--surface);
  border: 1px dashed var(--border);
  padding: 0.8rem 1rem;
  border-radius: var(--radius);
  color: var(--text-muted);
  font-size: 0.9rem;
  margin-bottom: 1.25rem;
}
.external-pointer-note {
  background: #f5f7fa;
  border: 1px solid #c5d3e3;
  border-radius: var(--radius);
  padding: 0.9rem 1rem;
}

/* Layer 1.5 Single-Level (+) Accordions (FoM T4 Pattern + Modern Web Guidance) */
.accordion-group {
  margin: 1.5rem 0;
}
.accordion-group-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  border-bottom: 2px solid var(--border);
  padding-bottom: 0.35rem;
  margin-bottom: 0.65rem;
}
.accordion-group-header h2 {
  margin: 0;
  font-size: 1.15rem;
}
.accordion-toggle-all {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 0.25rem 0.65rem;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text);
  cursor: pointer;
  min-block-size: 32px;
}
.accordion-toggle-all:hover { background: var(--surface-alt); }
.lws-accordion-item {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  margin-bottom: 0.5rem;
  background: #fff;
}
.lws-accordion-item > summary {
  list-style: none;
  cursor: pointer;
  padding: 0.7rem 0.9rem;
  font-weight: 700;
  color: var(--text);
  background: var(--surface);
  display: flex;
  align-items: center;
  gap: 0.65rem;
  min-block-size: 44px;
}
.lws-accordion-item > summary::-webkit-details-marker { display: none; }
.lws-accordion-item > summary::before {
  content: "+";
  display: inline-flex;
  align-items: center;
  justify-content: center;
  inline-size: 1.35rem;
  block-size: 1.35rem;
  flex-shrink: 0;
  border: 1px solid var(--accent);
  border-radius: 3px;
  color: var(--accent);
  font-weight: 700;
  font-size: 1rem;
  line-height: 1;
}
.lws-accordion-item[open] > summary::before {
  content: "−";
  background: var(--accent);
  color: #fff;
}
.lws-accordion-item > summary:hover { background: var(--surface-alt); }
.accordion-summary-badges {
  margin-left: auto;
  display: inline-flex;
  gap: 0.35rem;
  flex-wrap: wrap;
}
.accordion-panel {
  padding: 0.85rem 1rem 1rem;
  border-top: 1px solid var(--border);
}
.accordion-source-meta {
  font-size: 0.78rem;
  color: var(--text-muted);
  margin: 0 0 0.6rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px dashed var(--border);
}
@media (prefers-reduced-motion: no-preference) {
  .lws-accordion-item::details-content {
    interpolate-size: allow-keywords;
    overflow: clip;
    contain: layout;
    transition: block-size 0.22s ease-in-out, content-visibility 0.22s allow-discrete;
  }
  .lws-accordion-item:not([open])::details-content {
    block-size: 0;
  }
}

/* Merged Static Prose Sections */
.merged-prose-section {
  margin: 1.4rem 0;
  padding-top: 0.85rem;
  border-top: 1px solid var(--border);
}
.merged-prose-section h2 {
  margin: 0 0 0.5rem;
  font-size: 1.2rem;
}

/* Layer 1.5 Internal MarComm Gap Placeholders */
.gap-placeholder {
  background: #fffbeb;
  border: 2px dashed #b45309;
  border-radius: var(--radius);
  padding: 0.85rem 1rem;
  margin: 1rem 0;
}
.gap-placeholder-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.35rem;
}
.gap-placeholder h2 {
  margin: 0;
  font-size: 1.02rem;
  color: #78350f;
}
.gap-placeholder p {
  margin: 0.25rem 0 0;
  font-size: 0.9rem;
  color: #451a03;
}

/* Mobile-First Lateral Cross-Links */
.cross-links-section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 0.85rem 1rem;
  margin-top: 1.75rem;
}
.cross-links-section h2 {
  margin: 0 0 0.45rem;
  font-size: 1rem;
}
.cross-links-list {
  margin: 0;
  padding-left: 1.2rem;
}
.cross-links-list li { margin: 0.25rem 0; }
.cross-links-list a { color: var(--link); font-weight: 600; }

.site-footer {
  border-top: 1px solid var(--border);
  background: var(--surface);
  padding: 1rem;
  font-size: 0.82rem;
  color: var(--text-muted);
}
.site-footer-inner {
  max-width: 1200px;
  margin: 0 auto;
}

@media (max-width: 860px) {
  .mobile-nav-bar { display: block; }
  .layout-shell {
    grid-template-columns: 1fr;
    gap: 1rem;
    padding-top: 0.75rem;
  }
  .lws-sidebar[data-collapsed="true"] { display: none; }
  .lws-sidebar a { min-block-size: 44px; display: flex; align-items: center; }
  .child-nav-list { grid-template-columns: 1fr; }
}
"""

LAYER1_JS = """/* Accessible mobile sidebar toggle for Layer 1 preview (v0.1.0) */
(function () {
  var btn = document.getElementById('sidebar-toggle');
  var sidebar = document.getElementById('lws-sidebar');
  if (!btn || !sidebar) return;

  function syncForViewport() {
    if (window.matchMedia('(max-width: 860px)').matches) {
      var expanded = btn.getAttribute('aria-expanded') === 'true';
      sidebar.setAttribute('data-collapsed', expanded ? 'false' : 'true');
    } else {
      sidebar.removeAttribute('data-collapsed');
    }
  }

  btn.addEventListener('click', function () {
    var expanded = btn.getAttribute('aria-expanded') === 'true';
    var next = !expanded;
    btn.setAttribute('aria-expanded', String(next));
    sidebar.setAttribute('data-collapsed', next ? 'false' : 'true');
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && btn.getAttribute('aria-expanded') === 'true') {
      btn.setAttribute('aria-expanded', 'false');
      sidebar.setAttribute('data-collapsed', 'true');
      btn.focus();
    }
  });

  window.addEventListener('resize', syncForViewport);
  syncForViewport();

  /* Auto-open target single-level (+) accordion when linked via #acc-* hash */
  function openHashAccordion() {
    var hash = window.location.hash;
    if (!hash || hash.length < 2) return;
    var target = document.getElementById(hash.slice(1));
    if (target && target.tagName === 'DETAILS') {
      target.open = true;
      target.scrollIntoView({ behavior: 'auto', block: 'start' });
    }
  }
  window.addEventListener('hashchange', openHashAccordion);
  openHashAccordion();

  /* Optional Expand All / Collapse All per accordion group */
  document.querySelectorAll('.accordion-toggle-all').forEach(function (toggleBtn) {
    toggleBtn.addEventListener('click', function () {
      var group = toggleBtn.closest('.accordion-group');
      if (!group) return;
      var expand = toggleBtn.getAttribute('aria-expanded') !== 'true';
      group.querySelectorAll(':scope > details.lws-accordion-item').forEach(function (det) {
        det.open = expand;
      });
      toggleBtn.setAttribute('aria-expanded', String(expand));
      toggleBtn.textContent = expand ? 'Collapse all' : 'Expand all';
    });
  });
})();
"""


def _rel_href(from_draft_path: str, to_draft_path: str) -> str:
    """Compute a portable relative URL between two root-relative draft paths."""
    from_dir = "/" + from_draft_path.strip("/")
    if not from_dir.endswith("/"):
        from_dir += "/"
    to_clean = "/" + to_draft_path.strip("/")
    is_dir_target = to_draft_path.endswith("/") or to_draft_path == "/"
    if is_dir_target:
        target_file = posixpath.join(to_clean, "index.html")
    else:
        target_file = to_clean

    rel = posixpath.relpath(target_file, from_dir)
    if rel == "index.html":
        return "./"
    if rel.endswith("/index.html"):
        return rel[: -len("index.html")]
    return rel


def _rel_asset(from_draft_path: str, asset_rel: str) -> str:
    """Compute relative path from a draft page to /assets/<file>."""
    from_dir = "/" + from_draft_path.strip("/")
    if not from_dir.endswith("/"):
        from_dir += "/"
    return posixpath.relpath("/" + asset_rel.lstrip("/"), from_dir)


def _rewrite_body_links_to_relative(body_html: str, from_draft_path: str, valid_paths: set[str]) -> str:
    """Convert root-relative internal draft links (preserving #fragments) into portable relative paths."""
    if not body_html:
        return ""
    soup = BeautifulSoup(body_html, "html.parser")

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.lower().startswith(("http://", "https://", "mailto:", "tel:", "#")):
            continue
        if "#" in href:
            path_part, frag = href.split("#", 1)
            frag_suffix = f"#{frag}"
        else:
            path_part, frag_suffix = href, ""
        if path_part in valid_paths:
            rel_base = _rel_href(from_draft_path, path_part)
            if rel_base == "./" and frag_suffix:
                a["href"] = frag_suffix
            else:
                a["href"] = rel_base + frag_suffix

    # Wrap scraped data tables in keyboard-scrollable responsive regions
    for idx, table in enumerate(soup.find_all("table"), start=1):
        if table.find_parent(class_="table-wrapper"):
            continue
        wrapper = soup.new_tag(
            "div",
            attrs={
                "class": "table-wrapper",
                "tabindex": "0",
                "role": "region",
                "aria-label": f"Data table {idx}",
            },
        )
        table.wrap(wrapper)

    # Ensure every scraped <img> has an alt attribute for accessibility hygiene
    for img in soup.find_all("img"):
        if not img.has_attr("alt"):
            img["alt"] = ""

    return str(soup)


def _build_children_index(pages: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    children: dict[str, list[dict[str, Any]]] = {}
    for page in pages:
        parent = page.get("parent_path")
        if parent:
            children.setdefault(parent, []).append(page)
    return children


def _ancestors_for_page(page: dict[str, Any], by_path: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    chain: list[dict[str, Any]] = []
    curr: dict[str, Any] | None = page
    while curr is not None:
        chain.append(curr)
        parent_path = curr.get("parent_path")
        curr = by_path.get(parent_path) if parent_path else None
    chain.reverse()
    return chain


def _render_sidebar(
    current_path: str,
    by_path: dict[str, dict[str, Any]],
    children_by_parent: dict[str, list[dict[str, Any]]],
) -> str:
    """Render up to 4 levels of LWS sidebar navigation, expanding the active branch."""
    current_page = by_path.get(current_path)
    active_paths = {p["new_draft_path"] for p in _ancestors_for_page(current_page, by_path)} if current_page else {"/"}

    def render_branch(parent_path: str) -> str:
        kids = children_by_parent.get(parent_path, [])
        if not kids:
            return ""
        items: list[str] = []
        for child in kids:
            c_path = child["new_draft_path"]
            level = int(child["sidebar_level"])
            if level > 4:
                continue
            href = _rel_href(current_path, c_path)
            is_curr = c_path == current_path
            aria_curr = ' aria-current="page"' if is_curr else ""
            label = html_lib.escape(child["title"])

            # Always show Themes (L2) and Topics (L3) of active Theme; show L4 children of active Topic
            show_children = False
            if level == 2 and (c_path in active_paths or current_path == "/"):
                show_children = True
            elif level == 3 and c_path in active_paths:
                show_children = True

            sub_html = render_branch(c_path) if show_children else ""
            items.append(
                f'<li class="sidebar-level-{level}">'
                f'<a href="{html_lib.escape(href)}"{aria_curr}>{label}</a>'
                f"{sub_html}</li>"
            )
        return "<ul>" + "".join(items) + "</ul>"

    home_href = _rel_href(current_path, "/")
    home_curr = ' aria-current="page"' if current_path == "/" else ""
    return (
        '<aside id="lws-sidebar" class="lws-sidebar" data-collapsed="true">'
        '<p class="sidebar-heading">LWS Navigation (Max 4 Levels)</p>'
        '<nav aria-label="LWS section">'
        "<ul>"
        f'<li class="sidebar-level-1"><a href="{html_lib.escape(home_href)}"{home_curr}>LWS Home</a>'
        f"{render_branch('/')}</li>"
        "</ul>"
        "</nav>"
        "</aside>"
    )


def _render_breadcrumbs(
    page: dict[str, Any],
    by_path: dict[str, dict[str, Any]],
) -> str:
    ancestors = _ancestors_for_page(page, by_path)
    items: list[str] = []
    for idx, anc in enumerate(ancestors):
        title = html_lib.escape("LWS Home" if anc["new_draft_path"] == "/" else anc["title"])
        if idx == len(ancestors) - 1:
            items.append(f'<li aria-current="page">{title}</li>')
        else:
            href = _rel_href(page["new_draft_path"], anc["new_draft_path"])
            items.append(f'<li><a href="{html_lib.escape(href)}">{title}</a></li>')
    return (
        '<nav class="breadcrumb-bar" aria-label="Breadcrumb">'
        f'<ol class="breadcrumb-list">{"".join(items)}</ol>'
        "</nav>"
    )


def _render_metadata_bar(page: dict[str, Any]) -> str:
    """Render the Layer 1 review metadata bar on every relocated legacy page."""
    if not page.get("is_relocated_legacy"):
        return ""
    legacy = page.get("legacy", {})
    meta = page.get("metadata", {})
    page_id = html_lib.escape(page["page_id"])
    scope = html_lib.escape(meta.get("audience_scope", "General"))
    scope_note = meta.get("audience_note", "")
    scope_label = f"{scope} ({html_lib.escape(scope_note)})" if scope_note else scope
    prio = meta.get("priority_flag", "Low")
    status = html_lib.escape(meta.get("layer1_status", "Relocated 1-to-1"))
    old_url = legacy.get("old_live_url", "")
    legacy_bc = html_lib.escape(legacy.get("legacy_breadcrumb", ""))
    dup_paths = legacy.get("duplicate_menu_paths", [])

    prio_badge = (
        f'<span class="meta-pill meta-pill-prio">Priority: {html_lib.escape(prio)}</span>'
        if prio and prio != "Low"
        else '<span class="meta-pill">Priority: Low</span>'
    )
    old_link_html = (
        f'<a href="{html_lib.escape(old_url)}" target="_blank" rel="noopener">{html_lib.escape(old_url)}</a>'
        if old_url
        else "<em>Homepage / inline element</em>"
    )
    dup_html = ""
    if dup_paths:
        escaped = "; ".join(html_lib.escape(p) for p in dup_paths)
        dup_html = (
            f'<p class="l1-meta-row"><strong>Deduplicated Legacy Menu Pointers ({len(dup_paths)}):</strong> '
            f"{escaped}</p>"
        )

    return (
        '<section class="l1-meta-bar" aria-label="Layer 1 relocation metadata">'
        '<div class="l1-meta-grid">'
        f'<span class="meta-pill meta-pill-id">{page_id}</span>'
        f'<span class="meta-pill meta-pill-scope">Audience Scope: {scope_label}</span>'
        f"{prio_badge}"
        f'<span class="meta-pill">Status: {status}</span>'
        "</div>"
        f'<p class="l1-meta-row"><strong>Legacy Breadcrumb:</strong> {legacy_bc}</p>'
        f'<p class="l1-meta-row"><strong>Original Live MUN Page:</strong> {old_link_html}</p>'
        f"{dup_html}"
        "</section>"
    )


def _render_child_nav(
    page: dict[str, Any],
    children: list[dict[str, Any]],
) -> str:
    """Render 100% mobile-first in-page navigation for every hub page."""
    if not children:
        return ""
    heading = (
        "Explore All 5 LWS Themes (Mobile-First Directory)"
        if page["sidebar_level"] == 1
        else (
            f"Topics Under {html_lib.escape(page['title'])}"
            if page["sidebar_level"] == 2
            else f"Relocated Pages Under {html_lib.escape(page['title'])} (Level 4)"
        )
    )
    cards: list[str] = []
    for child in children:
        href = _rel_href(page["new_draft_path"], child["new_draft_path"])
        title = html_lib.escape(child["title"])
        meta = child.get("metadata", {})
        prio = meta.get("priority_flag", "Low")
        scope = meta.get("audience_scope", "General")
        meta_bits = [child["page_id"], scope]
        if prio and prio != "Low":
            meta_bits.append(prio)
        if child.get("working_alt"):
            meta_bits.append(f"Alt: {child['working_alt']}")
        cards.append(
            '<li class="child-nav-card">'
            f'<a class="child-nav-title" href="{html_lib.escape(href)}">{title}</a>'
            f'<span class="child-nav-meta">{html_lib.escape(" · ".join(meta_bits))}</span>'
            "</li>"
        )
    return (
        '<section class="child-nav-section">'
        f"<h2>{heading}</h2>"
        f'<ul class="child-nav-list">{"".join(cards)}</ul>'
        "</section>"
    )


def _render_urgent_and_accreditation_callout(
    page: dict[str, Any],
    valid_paths: set[str],
) -> str:
    """Keep urgent distress & accreditation-critical Mistreatment pathways uncollapsed."""
    path = page["new_draft_path"]
    if path == "/":
        distressed = (
            _rel_href("/", "/academics-and-well-being/health-and-well-being/for-distressed-learners/")
            if "/academics-and-well-being/health-and-well-being/for-distressed-learners/" in valid_paths
            else _rel_href("/", "/academics-and-well-being/health-and-well-being/")
        )
        mistreatment = _rel_href("/", "/academics-and-well-being/mistreatment/")
        accomm = (
            _rel_href("/", "/academics-and-well-being/academic-supports/accommodations/")
            if "/academics-and-well-being/academic-supports/accommodations/" in valid_paths
            else _rel_href("/", "/academics-and-well-being/academic-supports/")
        )
        contact = _rel_href("/", "/about/contact/")
        return (
            '<div class="urgent-callout" role="note">'
            "<h2>Urgent Support &amp; Priority Pathways (Uncollapsed — Phase 1 Guardrail)</h2>"
            "<p>"
            f'<a href="{html_lib.escape(distressed)}"><strong>Need Urgent Help / For Distressed Learners</strong></a> · '
            f'<a href="{html_lib.escape(mistreatment)}"><strong>Mistreatment (Level 3)</strong></a> · '
            f'<a href="{html_lib.escape(accomm)}"><strong>Accommodations</strong></a> · '
            f'<a href="{html_lib.escape(contact)}"><strong>Book a Consultation / Contact</strong></a>'
            "</p>"
            "</div>"
        )
    if path == "/academics-and-well-being/health-and-well-being/":
        distressed = (
            _rel_href(path, "/academics-and-well-being/health-and-well-being/for-distressed-learners/")
            if "/academics-and-well-being/health-and-well-being/for-distressed-learners/" in valid_paths
            else ""
        )
        link_html = (
            f'<p><a href="{html_lib.escape(distressed)}"><strong>Go to For Distressed Learners (Relocated Live Contacts)</strong></a></p>'
            if distressed
            else ""
        )
        return (
            '<div class="urgent-callout" role="note">'
            "<h2>Need Urgent or After-Hours Support? (Always Uncollapsed)</h2>"
            "<p>Urgent and crisis support pathways remain permanently visible above navigation and content per LWS safety guardrails.</p>"
            f"{link_html}"
            "</div>"
        )
    return ""


def _render_html_shell(
    *,
    title: str,
    current_path: str,
    breadcrumb_html: str,
    sidebar_html: str,
    main_html: str,
    stage: str = "layer1",
) -> str:
    css_href = _rel_asset(current_path, "assets/layer1.css")
    js_href = _rel_asset(current_path, "assets/layer1.js")
    home_href = _rel_href(current_path, "/")
    audit_href = _rel_href(current_path, "/_audit/")
    safe_title = html_lib.escape(title)

    if stage == "layer1.5":
        banner_strong = "LAYER 1.5 RIGHT-SIZING PREVIEW (v0.2) — Subpages, Single-Level (+) Accordions &amp; Gap Audit"
        banner_sub = "(Non-live draft; wireframe layout)"
        audit_label = "Layer 1.5 Audit, Redirect Map &amp; Gap Report"
        title_suffix = "LWS Layer 1.5 Draft Preview"
        footer_ver = "v0.2 · Phase 1, Layer 1.5"
    else:
        banner_strong = "LAYER 1 STRUCTURE PREVIEW — 1-to-1 Content Relocation Only"
        banner_sub = "(Non-live draft; wireframe layout)"
        audit_label = "Review Summary &amp; Priority Decisions (P-01–P-10)"
        title_suffix = "LWS Layer 1 Draft Preview"
        footer_ver = "v0.1 · Phase 1, Layer 1"

    return f"""<!DOCTYPE html>
<html lang="en-CA">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>{safe_title} | {title_suffix}</title>
  <link rel="stylesheet" href="{html_lib.escape(css_href)}">
</head>
<body>
  <a href="#main-content" class="skip-link visually-hidden">Skip to main content</a>
  <div class="preview-banner" role="region" aria-label="Draft preview notice">
    <div class="preview-banner-inner">
      <span><strong>{banner_strong}</strong> {banner_sub}</span>
      <a href="{html_lib.escape(audit_href)}">{audit_label}</a>
    </div>
  </div>
  <header class="fom-frame-header">
    <div class="fom-frame-inner">
      <div>
        <div class="fom-unit-label">Memorial University · Faculty of Medicine</div>
        <a class="fom-site-brand" href="{html_lib.escape(home_href)}">Learner Well-Being and Success (LWS)</a>
      </div>
      <span class="fom-frame-note">[FoM T4 Global Header Frame — No Custom Top Tabs]</span>
    </div>
  </header>
  {breadcrumb_html}
  <div class="mobile-nav-bar">
    <button type="button" id="sidebar-toggle" class="sidebar-toggle-btn" aria-expanded="false" aria-controls="lws-sidebar">
      &#9776; LWS Sidebar Menu
    </button>
  </div>
  <div class="layout-shell">
    {sidebar_html}
    <main id="main-content" tabindex="-1">
      {main_html}
    </main>
  </div>
  <footer class="site-footer">
    <div class="site-footer-inner">
      NON-LIVE DRAFT PREVIEW ({footer_ver}). Built from offline local snapshot for LWS internal structural review only.
    </div>
  </footer>
  <script src="{html_lib.escape(js_href)}" defer></script>
</body>
</html>
"""


def _render_accordion_group(
    block: dict[str, Any],
    from_draft_path: str,
    valid_paths: set[str],
    group_idx: int,
) -> str:
    """Render a FoM T4 single-level (+) accordion group using native <details>/<summary>."""
    heading = html_lib.escape(block.get("heading", "Additional Information"))
    heading_id = f"acc-group-{group_idx}"
    items = block.get("items", [])
    if not items:
        return ""

    details_html: list[str] = []
    for item in items:
        acc_id = f"acc-{html_lib.escape(item['id'])}"
        title = html_lib.escape(item["title"])
        scope = item.get("audience_scope", "General")
        prio = item.get("priority_flag", "Low")
        badges = []
        if scope and scope not in {"General", "All / Multi-Campus"}:
            badges.append(f'<span class="meta-pill meta-pill-scope">{html_lib.escape(scope)}</span>')
        if prio and prio != "Low":
            badges.append(f'<span class="meta-pill meta-pill-prio">{html_lib.escape(prio)}</span>')
        badges_html = f'<span class="accordion-summary-badges">{"".join(badges)}</span>' if badges else ""

        old_url = item.get("old_live_url", "")
        src_parts = [f"Source: {html_lib.escape(item.get('legacy_page_id', ''))}"]
        if scope:
            src_parts.append(f"Audience: {html_lib.escape(scope)}")
        if old_url:
            src_parts.append(
                f'<a href="{html_lib.escape(old_url)}" target="_blank" rel="noopener">Original Live MUN Page</a>'
            )
        src_bar = f'<p class="accordion-source-meta">{" · ".join(src_parts)}</p>'

        panel_html = _rewrite_body_links_to_relative(item.get("html", ""), from_draft_path, valid_paths)
        details_html.append(
            f'<details class="lws-accordion-item" id="{acc_id}">'
            f"<summary><span>{title}</span>{badges_html}</summary>"
            f'<div class="accordion-panel">{src_bar}<div class="legacy-content">{panel_html}</div></div>'
            "</details>"
        )

    toggle_btn = (
        '<button type="button" class="accordion-toggle-all" aria-expanded="false">Expand all</button>'
        if len(items) > 1
        else ""
    )
    return (
        f'<section class="accordion-group" aria-labelledby="{heading_id}">'
        '<div class="accordion-group-header">'
        f'<h2 id="{heading_id}">{heading}</h2>'
        f"{toggle_btn}"
        "</div>"
        f'{"".join(details_html)}'
        "</section>"
    )


def _render_gap_placeholder(block: dict[str, Any]) -> str:
    """Render an internal MarComm gap placeholder with clean natural heading."""
    gap_id = html_lib.escape(block.get("gap_id", ""))
    heading = html_lib.escape(block.get("heading", "Additional Guidance Needed"))
    scope = html_lib.escape(block.get("audience_scope", "General"))
    prompt = html_lib.escape(block.get("placeholder_text", "[LWS TO CONFIRM: Missing content]"))
    return (
        f'<section class="gap-placeholder" id="gap-{gap_id.lower()}">'
        '<div class="gap-placeholder-header">'
        f'<span class="meta-pill meta-pill-prio">{gap_id}</span>'
        f'<span class="meta-pill meta-pill-scope">Audience: {scope}</span>'
        f"<h2>{heading}</h2>"
        "</div>"
        f"<p>{prompt}</p>"
        "</section>"
    )


def _render_cross_links(block: dict[str, Any], from_draft_path: str, valid_paths: set[str]) -> str:
    items = [it for it in block.get("items", []) if it.get("target_path") in valid_paths]
    if not items:
        return ""
    lis = "".join(
        f'<li><a href="{html_lib.escape(_rel_href(from_draft_path, it["target_path"]))}">'
        f'{html_lib.escape(it["label"])}</a></li>'
        for it in items
    )
    return (
        '<section class="cross-links-section">'
        "<h2>Related LWS Resources</h2>"
        f'<ul class="cross-links-list">{lis}</ul>'
        "</section>"
    )


def _render_audit_page(
    pages: list[dict[str, Any]],
    tracker_rows: list[dict[str, Any]],
    rules: dict[str, Any],
    by_path: dict[str, dict[str, Any]],
    children_by_parent: dict[str, list[dict[str, Any]]],
    stage: str = "layer1",
    redirect_rows: list[dict[str, Any]] | None = None,
    gap_summary: dict[str, Any] | None = None,
) -> str:
    """Render a non-nav review dashboard at /_audit/ listing P-01..P-10, right-sizing, redirects, and gaps."""
    audit_path = "/_audit/"
    relocated = [p for p in pages if p.get("is_relocated_legacy")]
    dups = [r for r in tracker_rows if r.get("layer1_status") == "Duplicate Menu Link"]
    triage = [p for p in pages if p["metadata"].get("layer1_status") == "Needs Triage (Auto-Discovered)"]
    folded_count = sum(
        len(b.get("items", []))
        for p in pages
        for b in p.get("blocks", [])
        if b.get("type") == "accordion_group"
    )
    retired_only = [
        r for r in (redirect_rows or []) if r.get("disposition") == "Retired / Redirected"
    ]

    prio_rows = []
    for item in rules.get("priority_decisions", []):
        target_path = item["draft_path"]
        if target_path in by_path:
            href = _rel_href(audit_path, target_path)
            draft_cell = f'<a href="{html_lib.escape(href)}">{html_lib.escape(target_path)}</a>'
        else:
            draft_cell = f'<span>{html_lib.escape(target_path)} <em>(moved / renamed / retired)</em></span>'
        prio_rows.append(
            "<tr>"
            f'<td><strong>{html_lib.escape(item["priority_id"])}</strong></td>'
            f'<td>{html_lib.escape(item["decision_topic"])}</td>'
            f"<td>{draft_cell}</td>"
            f'<td><a href="{html_lib.escape(item["old_live_url"])}" target="_blank" rel="noopener">Live MUN</a></td>'
            f'<td>{html_lib.escape(item["proposed_strawman"])}</td>'
            "</tr>"
        )

    dup_items = "".join(
        f'<li><strong>{html_lib.escape(r["legacy_title"])}</strong> — {html_lib.escape(r["legacy_breadcrumb"])} '
        f'→ <a href="{html_lib.escape(_rel_href(audit_path, r["new_draft_path"].split("#")[0]))}">{html_lib.escape(r["new_draft_path"])}</a></li>'
        for r in dups
        if r.get("new_draft_path", "").split("#")[0] in by_path
    ) or "<li>None detected.</li>"

    triage_items = "".join(
        f'<li><a href="{html_lib.escape(_rel_href(audit_path, p["new_draft_path"]))}">{html_lib.escape(p["title"])}</a> '
        f'({html_lib.escape(p["legacy"]["legacy_breadcrumb"])})</li>'
        for p in triage
    ) or "<li>None — 100% of crawled legacy pages matched explicit mapping rules.</li>"

    gap_html = ""
    if gap_summary:
        gap_rows = []
        for f in gap_summary.get("findings", []):
            t_path = f["target_path"]
            link_cell = (
                f'<a href="{html_lib.escape(_rel_href(audit_path, t_path))}#gap-{html_lib.escape(f["gap_id"].lower())}">'
                f'{html_lib.escape(f["topic"])}</a>'
                if f["status"] == "Missing" and t_path in by_path
                else (
                    f'<a href="{html_lib.escape(_rel_href(audit_path, t_path))}">{html_lib.escape(f["topic"])}</a>'
                    if t_path in by_path
                    else html_lib.escape(f["topic"])
                )
            )
            badge = (
                '<span class="meta-pill meta-pill-prio">Missing</span>'
                if f["status"] == "Missing"
                else '<span class="meta-pill meta-pill-scope">Covered</span>'
            )
            gap_rows.append(
                "<tr>"
                f'<td><strong>{html_lib.escape(f["gap_id"])}</strong></td>'
                f"<td>{html_lib.escape(f['theme'])} → {link_cell}</td>"
                f"<td>{badge}</td>"
                f'<td>{html_lib.escape(f["audience_scope"])}</td>'
                f'<td>{html_lib.escape(f["natural_heading"])}</td>'
                "</tr>"
            )
        gap_html = (
            "<h2>Internal MarComm Coverage Gap Audit (Master Spec Section 6)</h2>"
            f"<p><strong>{gap_summary['covered_count']}</strong> Covered · "
            f"<strong>{gap_summary['missing_count']}</strong> Missing placeholders inserted "
            f"(<code>[LWS TO CONFIRM: Missing content]</code>).</p>"
            '<div class="table-wrapper" tabindex="0" role="region" aria-label="MarComm gap audit">'
            '<table class="audit-table">'
            "<thead><tr><th scope='col'>Gap ID</th><th scope='col'>Theme → Topic</th>"
            "<th scope='col'>Status</th><th scope='col'>Audience</th>"
            "<th scope='col'>Public Section Heading</th></tr></thead>"
            f"<tbody>{''.join(gap_rows)}</tbody></table></div>"
        )

    redirect_html = ""
    if redirect_rows:
        r_rows = []
        for r in redirect_rows:
            if r["disposition"] in {"Folded into (+) Accordion", "Merged into Parent Page", "Retired / Redirected"} or r.get("external_link_alert"):
                dest = r["final_destination_path"]
                base_p, frag = (dest.split("#", 1) + [""])[:2]
                if base_p in by_path:
                    dest_href = _rel_href(audit_path, base_p) + (f"#{frag}" if frag else "")
                    dest_cell = f'<a href="{html_lib.escape(dest_href)}">{html_lib.escape(dest)}</a>'
                else:
                    dest_cell = html_lib.escape(dest)
                r_rows.append(
                    "<tr>"
                    f'<td>{html_lib.escape(r["page_id"])}</td>'
                    f'<td>{html_lib.escape(r["legacy_title"])}</td>'
                    f'<td>{html_lib.escape(r["disposition"])}</td>'
                    f"<td>{dest_cell}</td>"
                    f'<td>{html_lib.escape(r.get("external_link_alert", ""))}</td>'
                    "</tr>"
                )
        redirect_html = (
            f"<h2>Layer 1.5 Redirect &amp; Disposition Highlights ({len(redirect_rows)} total legacy URLs in <code>data/redirect_map.csv</code>)</h2>"
            '<div class="table-wrapper" tabindex="0" role="region" aria-label="Redirect map highlights">'
            '<table class="audit-table">'
            "<thead><tr><th scope='col'>Page ID</th><th scope='col'>Legacy Title</th>"
            "<th scope='col'>Disposition</th><th scope='col'>Final Destination</th>"
            "<th scope='col'>External Link Alert</th></tr></thead>"
            f"<tbody>{''.join(r_rows)}</tbody></table></div>"
        )

    heading_title = (
        "Layer 1.5 Right-Sizing, Redirect &amp; Gap Audit (v0.2)"
        if stage == "layer1.5"
        else "Layer 1 Review Summary &amp; Audit"
    )
    main_html = (
        f'<div class="page-header"><h1>{heading_title}</h1></div>'
        f"<p><strong>Active Pages in Draft Tree (Levels 1–4):</strong> {len(pages)} "
        f"(<strong>{len(relocated)}</strong> relocated legacy pages/elements, "
        f"<strong>{folded_count}</strong> items folded into single-level <code>(+)</code> accordions, "
        f"<strong>{len(retired_only)}</strong> pages retired with redirects, "
        f"<strong>{len(dups)}</strong> duplicate legacy sidebar pointers deduplicated, "
        f"<strong>{len(triage)}</strong> auto-discovered triage pages).</p>"
        f"{gap_html}"
        f"{redirect_html}"
        "<h2>10 Priority Structural Decisions (P-01 to P-10)</h2>"
        '<div class="table-wrapper" tabindex="0" role="region" aria-label="Priority structural decisions">'
        '<table class="audit-table">'
        "<thead><tr><th scope='col'>ID</th><th scope='col'>Decision Topic</th>"
        "<th scope='col'>New Draft Page</th><th scope='col'>Old Live URL</th>"
        "<th scope='col'>Proposed Merged Strawman</th></tr></thead>"
        f"<tbody>{''.join(prio_rows)}</tbody></table></div>"
        "<h2>Deduplicated Legacy Sidebar Links</h2>"
        f"<ul>{dup_items}</ul>"
        "<h2>Auto-Discovered Pages Requiring Triage</h2>"
        f"<ul>{triage_items}</ul>"
    )
    bc_html = (
        '<nav class="breadcrumb-bar" aria-label="Breadcrumb"><ol class="breadcrumb-list">'
        f'<li><a href="{html_lib.escape(_rel_href(audit_path, "/"))}">LWS Home</a></li>'
        '<li aria-current="page">Review &amp; Audit Summary</li>'
        "</ol></nav>"
    )
    sidebar_html = _render_sidebar(audit_path, by_path, children_by_parent)
    return _render_html_shell(
        title="Review & Audit Summary",
        current_path=audit_path,
        breadcrumb_html=bc_html,
        sidebar_html=sidebar_html,
        main_html=main_html,
        stage=stage,
    )


def build_static_site(
    pages: list[dict[str, Any]],
    tracker_rows: list[dict[str, Any]],
    dist_dir: Path | str = Path("dist"),
    rules: dict[str, Any] | None = None,
    stage: str = "layer1",
    redirect_rows: list[dict[str, Any]] | None = None,
    gap_summary: dict[str, Any] | None = None,
) -> Path:
    """Compile structured /content/pages/ data into /dist/ wireframe static HTML."""
    rules = rules or load_mapping_rules()
    out = Path(dist_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Clear stale HTML files inside dist/ before writing fresh output
    for stale in out.rglob("*.html"):
        stale.unlink()

    assets_dir = out / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "layer1.css").write_text(LAYER1_CSS, encoding="utf-8")
    (assets_dir / "layer1.js").write_text(LAYER1_JS, encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    by_path = {p["new_draft_path"]: p for p in pages}
    valid_paths = set(by_path.keys())
    children_by_parent = _build_children_index(pages)

    for page in pages:
        draft_path = page["new_draft_path"]
        kids = children_by_parent.get(draft_path, [])
        working_alt = page.get("working_alt", "")
        alt_html = (
            f'<p class="working-alt-note">Working alternative label for review: {html_lib.escape(working_alt)}</p>'
            if working_alt
            else ""
        )

        header_html = (
            '<div class="page-header">'
            f"<h1>{html_lib.escape(page['title'])}</h1>"
            f"{alt_html}"
            "</div>"
        )
        meta_html = _render_metadata_bar(page)
        urgent_html = _render_urgent_and_accreditation_callout(page, valid_paths)
        child_nav_html = _render_child_nav(page, kids)

        body_parts: list[str] = []
        acc_group_idx = 0
        for block in page.get("blocks", []):
            btype = block.get("type")
            if btype == "legacy_html" and block.get("html"):
                rewritten = _rewrite_body_links_to_relative(block["html"], draft_path, valid_paths)
                body_parts.append(f'<div class="legacy-content">{rewritten}</div>')
            elif btype == "prose" and block.get("html"):
                sec_id = html_lib.escape(block.get("id", ""))
                heading = html_lib.escape(block.get("heading", ""))
                rewritten = _rewrite_body_links_to_relative(block["html"], draft_path, valid_paths)
                body_parts.append(
                    f'<section class="merged-prose-section" id="{sec_id}">'
                    f"<h2>{heading}</h2>"
                    f'<div class="legacy-content">{rewritten}</div>'
                    "</section>"
                )
            elif btype == "accordion_group":
                acc_group_idx += 1
                rendered = _render_accordion_group(block, draft_path, valid_paths, acc_group_idx)
                if rendered:
                    body_parts.append(rendered)
            elif btype == "gap_placeholder":
                body_parts.append(_render_gap_placeholder(block))
            elif btype == "cross_links":
                rendered_cl = _render_cross_links(block, draft_path, valid_paths)
                if rendered_cl:
                    body_parts.append(rendered_cl)

        if not body_parts:
            body_parts.append(
                '<div class="hub-placeholder-note">'
                "[STRUCTURAL HUB — No single 1-to-1 legacy landing page existed here. "
                "All child pages under this section are linked above.]"
                "</div>"
            )

        main_html = header_html + meta_html + urgent_html + child_nav_html + "".join(body_parts)
        breadcrumb_html = _render_breadcrumbs(page, by_path)
        sidebar_html = _render_sidebar(draft_path, by_path, children_by_parent)

        full_html = _render_html_shell(
            title=page["title"],
            current_path=draft_path,
            breadcrumb_html=breadcrumb_html,
            sidebar_html=sidebar_html,
            main_html=main_html,
            stage=stage,
        )

        rel = draft_path.strip("/")
        dest_file = out / "index.html" if not rel else out / rel / "index.html"
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_text(full_html, encoding="utf-8")

    # Write non-nav review summary page
    audit_file = out / "_audit" / "index.html"
    audit_file.parent.mkdir(parents=True, exist_ok=True)
    audit_file.write_text(
        _render_audit_page(
            pages,
            tracker_rows,
            rules,
            by_path,
            children_by_parent,
            stage=stage,
            redirect_rows=redirect_rows,
            gap_summary=gap_summary,
        ),
        encoding="utf-8",
    )

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build wireframe-plain Layer 1 static site into /dist/.")
    parser.add_argument("--content-dir", default="content/pages", help="Input structured content directory")
    parser.add_argument("--snapshot-dir", default="legacy_snapshot", help="Snapshot directory (for duplicate summary)")
    parser.add_argument("--rules", default=str(DEFAULT_RULES_PATH), help="Mapping rules JSON")
    parser.add_argument("--dist-dir", default="dist", help="Output static site directory")
    args = parser.parse_args()

    rules = load_mapping_rules(args.rules)
    pages = load_content_files(args.content_dir)
    tracker_rows: list[dict[str, Any]] = []
    if Path(args.snapshot_dir, "manifest.json").exists():
        _, tracker_rows = map_snapshot_to_content(load_snapshot(args.snapshot_dir), rules)

    out = build_static_site(pages, tracker_rows, args.dist_dir, rules=rules)
    html_count = len(list(out.rglob("*.html")))
    print(f"Built {html_count} wireframe HTML pages into {out}/ (noindex, nofollow enabled).")


if __name__ == "__main__":
    main()

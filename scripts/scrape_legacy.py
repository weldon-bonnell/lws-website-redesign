"""Subtree-scoped MUN LWS legacy website crawler and offline archiver (v0.1.0).

Crawls https://www.mun.ca/medicine/administrative-departments/learner-well-being-and-success/
and all internal LWS child HTML pages without leaving the LWS subtree. Preserves
external URLs, mailto:/tel: links, and PDF/document links cleanly, saving both
structured JSON and Git-diffable Markdown snapshots into /legacy_snapshot/.
"""

from __future__ import annotations

import argparse
from collections import deque
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
import requests

from scripts.common import (
    LWS_ROOT_URL,
    classify_link,
    is_crawlable_html_url,
    is_in_lws_subtree,
    normalize_url,
    rel_lws_path,
    snapshot_slug_for_url,
)

USER_AGENT = "LWS-Website-Redesign-Archiver/0.1.0 (Memorial University FoM Internal)"


def _clean_whitespace(text: str) -> str:
    """Collapse internal runs of whitespace into single spaces."""
    return re.sub(r"\s+", " ", text or "").strip()


def _extract_title(soup: BeautifulSoup, page_url: str) -> str:
    """Extract the real T4 page title (avoiding masthead 'Faculty of Medicine' H1s)."""
    page_h1 = soup.select_one("h1.page-title")
    if page_h1:
        title = _clean_whitespace(page_h1.get_text(" ", strip=True))
        if title:
            return title

    main_h1 = soup.select_one("#content-body h1, main h1")
    if main_h1:
        title = _clean_whitespace(main_h1.get_text(" ", strip=True))
        if title:
            return title

    if soup.title and soup.title.string:
        raw = _clean_whitespace(soup.title.string)
        return raw.split("|")[0].strip()

    rel = rel_lws_path(page_url).strip("/")
    return rel.rsplit("/", 1)[-1].replace("-", " ").title() if rel else "Learner Well-Being and Success"


def _extract_breadcrumb(soup: BeautifulSoup, page_url: str, title: str) -> str:
    """Extract the LWS-relative breadcrumb trail from T4's ul.breadcrumb."""
    bc_el = soup.select_one("ul.breadcrumb")
    if bc_el:
        parts = [_clean_whitespace(li.get_text(" ", strip=True)) for li in bc_el.find_all("li")]
        parts = [p for p in parts if p]
        for idx, part in enumerate(parts):
            if "learner well-being" in part.lower():
                return " > ".join(parts[idx:])
        filtered = [p for p in parts if p.lower() not in {"home", "administrative departments"}]
        if filtered:
            return " > ".join(filtered)

    rel = rel_lws_path(page_url).strip("/")
    if not rel:
        return "Learner Well-Being and Success"
    segs = [seg.replace("--", " & ").replace("-", " ").title() for seg in rel.split("/")]
    segs[-1] = title
    return " > ".join(["Learner Well-Being and Success", *segs])


def _select_main_container(soup: BeautifulSoup) -> Tag:
    """Locate the T4 main content container cleanly excluding global chrome."""
    for selector in ("#sb-content-inside", "#content-body main", "main", "#content-body"):
        found = soup.select_one(selector)
        if found is not None:
            return found
    return soup.body or soup


def _clean_content_soup(container: Tag, page_url: str) -> tuple[str, list[dict[str, str]]]:
    """Sanitize extracted T4 HTML, absolutize links/images, and catalogue outbound links."""
    fragment = BeautifulSoup(str(container), "html.parser")
    root = fragment.find() or fragment

    for bad in root.find_all(["script", "style", "noscript", "iframe"]):
        # Preserve embedded YouTube/Vimeo iframes as clean links rather than silently losing videos
        if bad.name == "iframe" and bad.get("src"):
            src = normalize_url(bad["src"], page_url)
            link_tag = fragment.new_tag("p")
            a_tag = fragment.new_tag("a", href=src)
            a_tag.string = f"Embedded Media: {src}"
            link_tag.append(a_tag)
            bad.replace_with(link_tag)
        else:
            bad.decompose()

    for comment in root.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()

    # Remove empty T4 internal anchor spans like <span id="d.en.208552"></span>
    for span in root.find_all("span", id=True):
        if span["id"].startswith("d.en.") and not span.get_text(strip=True) and not span.find():
            span.decompose()

    outbound_links: list[dict[str, str]] = []
    seen_links: set[tuple[str, str]] = set()

    for a in root.find_all("a", href=True):
        raw_href = a["href"].strip()
        if not raw_href:
            continue
        if raw_href.lower().startswith(("mailto:", "tel:", "#")):
            abs_href = raw_href
        elif raw_href.lower().startswith("javascript:"):
            continue
        else:
            abs_href = normalize_url(urljoin(page_url, raw_href))
        a["href"] = abs_href

        link_text = _clean_whitespace(a.get_text(" ", strip=True))
        if not link_text:
            img = a.find("img")
            if img and img.get("alt"):
                link_text = _clean_whitespace(img["alt"])
        key = (abs_href, link_text)
        if key not in seen_links:
            seen_links.add(key)
            outbound_links.append(
                {
                    "text": link_text,
                    "href": abs_href,
                    "kind": classify_link(abs_href),
                }
            )

    for img in root.find_all("img", src=True):
        raw_src = img["src"].strip()
        if raw_src and not raw_src.startswith("data:"):
            img["src"] = normalize_url(urljoin(page_url, raw_src))

    # Strip inline event handlers for clean preview HTML
    for el in root.find_all(True):
        for attr in list(el.attrs):
            if attr.lower().startswith("on"):
                del el.attrs[attr]

    inner_html = root.decode_contents().strip()
    return inner_html, outbound_links


def html_to_markdown(body_html: str) -> str:
    """Convert cleaned HTML into readable, Git-diffable Markdown using stdlib + BS4."""
    soup = BeautifulSoup(body_html or "", "html.parser")
    lines: list[str] = []

    def render_inline(node: Any) -> str:
        if isinstance(node, NavigableString):
            return re.sub(r"\s+", " ", str(node))
        if not isinstance(node, Tag):
            return ""
        name = node.name.lower()
        if name == "br":
            return "\n"
        if name in {"strong", "b"}:
            inner = "".join(render_inline(c) for c in node.children).strip()
            return f"**{inner}**" if inner else ""
        if name in {"em", "i"}:
            inner = "".join(render_inline(c) for c in node.children).strip()
            return f"*{inner}*" if inner else ""
        if name == "a":
            href = node.get("href", "").strip()
            inner = "".join(render_inline(c) for c in node.children).strip()
            if not inner:
                img = node.find("img")
                inner = _clean_whitespace(img.get("alt", "")) if img else href
            return f"[{inner}]({href})" if href else inner
        if name == "img":
            alt = _clean_whitespace(node.get("alt", "Image"))
            src = node.get("src", "").strip()
            return f"![{alt}]({src})" if src else ""
        return "".join(render_inline(c) for c in node.children)

    def render_block(node: Any, list_depth: int = 0) -> None:
        if isinstance(node, NavigableString):
            text = _clean_whitespace(str(node))
            if text:
                lines.append(text)
            return
        if not isinstance(node, Tag):
            return
        name = node.name.lower()
        if name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(name[1])
            text = _clean_whitespace("".join(render_inline(c) for c in node.children))
            if text:
                lines.append("")
                lines.append(f"{'#' * level} {text}")
                lines.append("")
        elif name == "p":
            text = "".join(render_inline(c) for c in node.children).strip()
            text = re.sub(r"[ \t]+", " ", text)
            if text:
                lines.append(text)
                lines.append("")
        elif name in {"ul", "ol"}:
            for idx, li in enumerate(node.find_all("li", recursive=False), start=1):
                prefix = f"{'  ' * list_depth}{idx}. " if name == "ol" else f"{'  ' * list_depth}- "
                inline_parts = []
                nested_lists = []
                for child in li.children:
                    if isinstance(child, Tag) and child.name.lower() in {"ul", "ol"}:
                        nested_lists.append(child)
                    else:
                        inline_parts.append(render_inline(child))
                text = _clean_whitespace("".join(inline_parts))
                if text:
                    lines.append(f"{prefix}{text}")
                for nl in nested_lists:
                    render_block(nl, list_depth + 1)
            if list_depth == 0:
                lines.append("")
        elif name == "table":
            rows = node.find_all("tr")
            if rows:
                parsed_rows = []
                for tr in rows:
                    cells = [
                        _clean_whitespace("".join(render_inline(c) for c in cell.children)).replace("|", "\\|")
                        for cell in tr.find_all(["th", "td"])
                    ]
                    if cells:
                        parsed_rows.append(cells)
                if parsed_rows:
                    col_count = max(len(r) for r in parsed_rows)
                    padded = [r + [""] * (col_count - len(r)) for r in parsed_rows]
                    lines.append("| " + " | ".join(padded[0]) + " |")
                    lines.append("| " + " | ".join(["---"] * col_count) + " |")
                    for r in padded[1:]:
                        lines.append("| " + " | ".join(r) + " |")
                    lines.append("")
        elif name == "hr":
            lines.append("---")
            lines.append("")
        else:
            for child in node.children:
                render_block(child, list_depth)

    for child in soup.children:
        render_block(child)

    md = "\n".join(lines)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    return md


def extract_lws_sidebar_entries(html: str, page_url: str) -> list[dict[str, Any]]:
    """Extract the LWS branch items from MUN T4's #left-menu sidebar."""
    soup = BeautifulSoup(html, "html.parser")
    left_menu = soup.select_one("#left-menu")
    if left_menu is None:
        return []

    lws_li: Tag | None = None
    for a in left_menu.find_all("a", href=True):
        norm = normalize_url(a["href"], page_url)
        if norm == LWS_ROOT_URL:
            lws_li = a.find_parent("li")
            break
    if lws_li is None:
        return []

    entries: list[dict[str, Any]] = []

    def walk_ul(ul: Tag, prefix: list[str]) -> None:
        for li in ul.find_all("li", recursive=False):
            anchor = li.find("a", recursive=False)
            if anchor is None:
                span = li.find("span", recursive=False)
                if span:
                    anchor = span.find("a")
            if anchor is None or not anchor.get("href"):
                continue
            title = _clean_whitespace(anchor.get_text(" ", strip=True))
            href = normalize_url(anchor["href"], page_url)
            path_parts = [*prefix, title]
            entries.append(
                {
                    "title": title,
                    "menu_path": " > ".join(path_parts),
                    "url": href,
                    "depth_in_lws": len(path_parts),
                    "in_lws_subtree": is_in_lws_subtree(href),
                }
            )
            child_ul = li.find("ul", recursive=False)
            if child_ul is not None:
                walk_ul(child_ul, path_parts)

    root_ul = lws_li.find("ul", recursive=False)
    if root_ul is not None:
        walk_ul(root_ul, [])
    return entries


def extract_page_data(html: str, page_url: str) -> dict[str, Any]:
    """Extract clean metadata, sanitized HTML, Markdown, and outbound links from a MUN T4 page."""
    soup = BeautifulSoup(html, "html.parser")
    title = _extract_title(soup, page_url)
    breadcrumb = _extract_breadcrumb(soup, page_url, title)
    container = _select_main_container(soup)
    body_html, outbound_links = _clean_content_soup(container, page_url)
    body_markdown = html_to_markdown(body_html)

    return {
        "old_live_url": normalize_url(page_url),
        "legacy_title": title,
        "legacy_breadcrumb": breadcrumb,
        "body_html": body_html,
        "body_markdown": body_markdown,
        "outbound_links": outbound_links,
    }


def _render_markdown_snapshot(page: dict[str, Any]) -> str:
    """Format a diff-friendly Markdown file with deterministic YAML-like frontmatter."""
    header = [
        "---",
        f'legacy_title: "{page["legacy_title"].replace(chr(34), chr(39))}"',
        f'legacy_breadcrumb: "{page["legacy_breadcrumb"].replace(chr(34), chr(39))}"',
        f'old_live_url: "{page["old_live_url"]}"',
        f'http_status: {page["http_status"]}',
        "---",
        "",
        f'# {page["legacy_title"]}',
        "",
    ]
    return "\n".join(header) + (page.get("body_markdown") or "") + "\n"


def crawl_lws_site(
    root_url: str = LWS_ROOT_URL,
    output_dir: Path | str = Path("legacy_snapshot"),
    delay: float = 0.2,
    max_pages: int = 300,
    timeout: int = 20,
) -> dict[str, Any]:
    """Crawl the LWS subtree politely and write an offline-safe local snapshot."""
    out_path = Path(output_dir)
    pages_dir = out_path / "pages"
    md_dir = out_path / "markdown"
    pages_dir.mkdir(parents=True, exist_ok=True)
    md_dir.mkdir(parents=True, exist_ok=True)

    # Clear stale page/markdown files before writing fresh crawl output
    for stale in list(pages_dir.glob("*.json")) + list(md_dir.glob("*.md")):
        stale.unlink()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    root_norm = normalize_url(root_url)
    queue: deque[str] = deque([root_norm])
    queued: set[str] = {root_norm}
    visited: set[str] = set()

    crawled_pages: dict[str, dict[str, Any]] = {}
    sidebar_paths_by_url: dict[str, list[str]] = {}
    sidebar_title_by_url: dict[str, str] = {}
    external_sidebar_pointers: dict[str, dict[str, Any]] = {}
    errors_or_redirects: list[dict[str, Any]] = []

    while queue and len(visited) < max_pages:
        url = queue.popleft()
        if url in visited:
            continue
        visited.add(url)

        try:
            resp = session.get(url, timeout=timeout, allow_redirects=True)
        except requests.RequestException as exc:
            errors_or_redirects.append(
                {"requested_url": url, "error": str(exc), "kind": "request_error"}
            )
            continue

        final_url = normalize_url(resp.url)
        content_type = (resp.headers.get("Content-Type") or "").lower()

        if resp.status_code >= 400:
            errors_or_redirects.append(
                {
                    "requested_url": url,
                    "final_url": final_url,
                    "http_status": resp.status_code,
                    "kind": "http_error",
                }
            )
            continue

        if not is_in_lws_subtree(final_url):
            errors_or_redirects.append(
                {
                    "requested_url": url,
                    "final_url": final_url,
                    "http_status": resp.status_code,
                    "kind": "redirected_outside_lws",
                }
            )
            continue

        if "text/html" not in content_type:
            errors_or_redirects.append(
                {
                    "requested_url": url,
                    "final_url": final_url,
                    "http_status": resp.status_code,
                    "content_type": content_type,
                    "kind": "non_html_skipped",
                }
            )
            continue

        if final_url in crawled_pages:
            # Duplicate alias redirected to an already crawled canonical LWS page
            if final_url != url:
                errors_or_redirects.append(
                    {
                        "requested_url": url,
                        "final_url": final_url,
                        "http_status": resp.status_code,
                        "kind": "internal_redirect_alias",
                    }
                )
            continue

        page_data = extract_page_data(resp.text, final_url)
        page_data["requested_url"] = url
        page_data["final_url"] = final_url
        page_data["http_status"] = resp.status_code

        # Collect LWS sidebar structure & detect duplicate/external menu pointers
        sidebar_entries = extract_lws_sidebar_entries(resp.text, final_url)
        for entry in sidebar_entries:
            entry_url = entry["url"]
            menu_path = entry["menu_path"]
            sidebar_paths_by_url.setdefault(entry_url, [])
            if menu_path not in sidebar_paths_by_url[entry_url]:
                sidebar_paths_by_url[entry_url].append(menu_path)
            sidebar_title_by_url.setdefault(entry_url, entry["title"])

            if entry["in_lws_subtree"]:
                if is_crawlable_html_url(entry_url) and entry_url not in queued:
                    queued.add(entry_url)
                    queue.append(entry_url)
            else:
                ext = external_sidebar_pointers.setdefault(
                    entry_url,
                    {
                        "title": entry["title"],
                        "url": entry_url,
                        "menu_path": menu_path,
                        "menu_paths": [],
                    },
                )
                if menu_path not in ext["menu_paths"]:
                    ext["menu_paths"].append(menu_path)

        # Also enqueue internal LWS HTML links discovered inside main body content
        for link in page_data["outbound_links"]:
            if link["kind"] == "internal_lws" and is_crawlable_html_url(link["href"]):
                if link["href"] not in queued:
                    queued.add(link["href"])
                    queue.append(link["href"])

        crawled_pages[final_url] = page_data
        if delay > 0:
            time.sleep(delay)

    # Finalize sidebar_occurrences & write deterministic snapshot files
    sorted_urls = sorted(crawled_pages.keys())
    pages_summary: list[dict[str, Any]] = []
    duplicate_sidebar_urls: dict[str, list[str]] = {}

    for url in sorted_urls:
        page = crawled_pages[url]
        occ = sorted(sidebar_paths_by_url.get(url, []))
        page["sidebar_occurrences"] = occ
        if len(occ) > 1:
            duplicate_sidebar_urls[url] = occ

        slug = snapshot_slug_for_url(url)
        json_rel = f"pages/{slug}.json"
        md_rel = f"markdown/{slug}.md"
        page["snapshot_file"] = json_rel
        page["markdown_file"] = md_rel

        (out_path / json_rel).write_text(
            json.dumps(page, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (out_path / md_rel).write_text(_render_markdown_snapshot(page), encoding="utf-8")

        pages_summary.append(
            {
                "old_live_url": page["old_live_url"],
                "legacy_title": page["legacy_title"],
                "legacy_breadcrumb": page["legacy_breadcrumb"],
                "http_status": page["http_status"],
                "sidebar_occurrences": occ,
                "outbound_link_count": len(page["outbound_links"]),
                "snapshot_file": json_rel,
                "markdown_file": md_rel,
            }
        )

    manifest = {
        "schema_version": "0.1.0",
        "root_url": root_norm,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "total_pages_crawled": len(pages_summary),
        "duplicate_sidebar_urls": duplicate_sidebar_urls,
        "external_sidebar_pointers": sorted(
            external_sidebar_pointers.values(), key=lambda x: x["menu_path"]
        ),
        "errors_or_redirects": errors_or_redirects,
        "pages": pages_summary,
    }
    (out_path / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def load_snapshot(snapshot_dir: Path | str = Path("legacy_snapshot")) -> dict[str, Any]:
    """Load the saved offline legacy snapshot (manifest + full per-page JSONs)."""
    snap_path = Path(snapshot_dir)
    manifest = json.loads((snap_path / "manifest.json").read_text(encoding="utf-8"))
    pages = []
    for entry in manifest["pages"]:
        page_json = json.loads((snap_path / entry["snapshot_file"]).read_text(encoding="utf-8"))
        pages.append(page_json)
    return {
        "root_url": manifest["root_url"],
        "scraped_at": manifest.get("scraped_at", ""),
        "pages": pages,
        "duplicate_sidebar_urls": manifest.get("duplicate_sidebar_urls", {}),
        "external_sidebar_pointers": manifest.get("external_sidebar_pointers", []),
        "errors_or_redirects": manifest.get("errors_or_redirects", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl and archive live MUN LWS subtree.")
    parser.add_argument("--root-url", default=LWS_ROOT_URL, help="Seed LWS root URL")
    parser.add_argument("--output-dir", default="legacy_snapshot", help="Snapshot output directory")
    parser.add_argument("--delay", type=float, default=0.2, help="Polite delay between requests (s)")
    parser.add_argument("--max-pages", type=int, default=300, help="Safety cap on crawled pages")
    args = parser.parse_args()

    manifest = crawl_lws_site(
        root_url=args.root_url,
        output_dir=Path(args.output_dir),
        delay=args.delay,
        max_pages=args.max_pages,
    )
    print(
        f"Crawled {manifest['total_pages_crawled']} LWS pages into {args.output_dir}/ "
        f"({len(manifest['duplicate_sidebar_urls'])} URLs with duplicate sidebar links, "
        f"{len(manifest['external_sidebar_pointers'])} external sidebar pointers, "
        f"{len(manifest['errors_or_redirects'])} errors/redirects)."
    )


if __name__ == "__main__":
    main()

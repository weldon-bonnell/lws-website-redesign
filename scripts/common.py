"""Shared constants, URL normalization, T4 slug helpers, and schemas (v0.1.0)."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse, urlunparse

VERSION = "0.1.0"

MUN_ORIGIN = "https://www.mun.ca"
LWS_ROOT_PATH = "/medicine/administrative-departments/learner-well-being-and-success/"
LWS_ROOT_URL = f"{MUN_ORIGIN}{LWS_ROOT_PATH}"

AUDIENCE_SCOPES = (
    "General",
    "NL",
    "PEI",
    "Residents",
    "Faculty and Staff",
    "All / Multi-Campus",
)

BINARY_EXTENSIONS = frozenset(
    {
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".zip",
        ".rar",
        ".gz",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".svg",
        ".webp",
        ".ico",
        ".mp3",
        ".mp4",
        ".mov",
        ".avi",
        ".wav",
        ".ics",
        ".csv",
        ".txt",
        ".rtf",
    }
)


def _has_file_extension(path: str) -> bool:
    """Return True if the final path segment looks like a file with an extension."""
    last_seg = path.rstrip("/").rsplit("/", 1)[-1]
    if "." not in last_seg:
        return False
    ext = "." + last_seg.rsplit(".", 1)[-1].lower()
    return ext in BINARY_EXTENSIONS or ext in {".html", ".htm", ".php", ".aspx", ".jsp", ".xml"}


def normalize_url(url: str, base_url: str | None = None) -> str:
    """Normalize a URL cleanly, resolving relative paths when base_url is provided.

    - Preserves mailto:, tel:, and javascript: schemes untouched.
    - Canonicalizes mun.ca / www.mun.ca to https://www.mun.ca.
    - Strips fragments and query parameters for MUN HTML pages (keeps query strings
      on external URLs such as Google Drive share links).
    - Ensures a trailing slash on directory-style MUN paths.
    """
    raw = (url or "").strip()
    if not raw:
        return ""
    lower = raw.lower()
    if lower.startswith(("mailto:", "tel:", "javascript:")):
        return raw
    if raw.startswith("#"):
        return raw

    resolved = urljoin(base_url, raw) if base_url else raw
    parsed = urlparse(resolved)
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()

    is_mun = netloc in {"mun.ca", "www.mun.ca"}
    if is_mun:
        scheme = "https"
        netloc = "www.mun.ca"

    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if is_mun and not _has_file_extension(path):
        if not path.endswith("/"):
            path += "/"

    query = "" if is_mun else parsed.query
    fragment = ""
    return urlunparse((scheme, netloc, path, "", query, fragment))


def is_in_lws_subtree(url: str) -> bool:
    """Return True strictly when url lives inside the LWS MUN subtree."""
    norm = normalize_url(url)
    if not norm.startswith("https://www.mun.ca/"):
        return False
    path = urlparse(norm).path
    root_no_slash = LWS_ROOT_PATH.rstrip("/")
    return path == LWS_ROOT_PATH or path == root_no_slash or path.startswith(LWS_ROOT_PATH)


def is_document_url(url: str) -> bool:
    """Return True if url points to a downloadable document or media binary."""
    parsed = urlparse(url)
    path_lower = parsed.path.lower()
    return any(path_lower.endswith(ext) for ext in BINARY_EXTENSIONS)


def is_crawlable_html_url(url: str) -> bool:
    """Return True iff url is an HTML page strictly inside the LWS subtree."""
    raw = (url or "").strip()
    if not raw or raw.lower().startswith(("mailto:", "tel:", "javascript:", "#")):
        return False
    norm = normalize_url(raw)
    if not is_in_lws_subtree(norm):
        return False
    return not is_document_url(norm)


def classify_link(href: str) -> str:
    """Classify an outbound href for auditing and preservation."""
    lower = (href or "").strip().lower()
    if lower.startswith("mailto:"):
        return "mailto"
    if lower.startswith("tel:"):
        return "tel"
    if lower.startswith("#"):
        return "anchor"
    if is_document_url(href):
        return "document"
    if is_in_lws_subtree(href):
        return "internal_lws"
    parsed = urlparse(href)
    if parsed.netloc.lower() in {"mun.ca", "www.mun.ca"}:
        return "internal_mun"
    return "external"


def rel_lws_path(url: str) -> str:
    """Return path relative to LWS_ROOT_PATH ('' for root, 'about-us/' for child)."""
    norm = normalize_url(url)
    path = urlparse(norm).path
    if path.startswith(LWS_ROOT_PATH):
        return path[len(LWS_ROOT_PATH) :].lstrip("/")
    if path.rstrip("/") == LWS_ROOT_PATH.rstrip("/"):
        return ""
    return path.lstrip("/")


def snapshot_slug_for_url(url: str) -> str:
    """Return deterministic filesystem-safe filename stem for a legacy LWS URL."""
    rel = rel_lws_path(url).strip("/")
    if not rel:
        return "index"
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", rel.replace("/", "__")).strip("-").lower()


def sanitize_slug(text: str) -> str:
    """Generate a clean FoM T4 URL-safe slug (no '&', commas, or parentheses)."""
    cleaned = (text or "").strip()
    cleaned = cleaned.replace("&", " and ")
    cleaned = cleaned.replace("’", "").replace("'", "")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    return cleaned.strip("-").lower()


def normalize_audience_scope(raw: str) -> tuple[str, str]:
    """Map descriptive audience strings to the strict 6-value controlled vocabulary.

    Returns (audience_scope, audience_note).
    """
    text = (raw or "").strip()
    if not text:
        return ("General", "")
    if text in AUDIENCE_SCOPES:
        return (text, "")

    lower = text.lower()
    if "faculty" in lower or "staff" in lower:
        return ("Faculty and Staff", "" if lower == "faculty and staff" else text)
    if "resident" in lower or "pgme" in lower:
        if "nl" in lower or "pei" in lower or "all" in lower or "ugme" in lower:
            return ("All / Multi-Campus", text)
        return ("Residents", "" if lower == "residents" else text)
    if "nl" in lower and "pei" in lower:
        return ("All / Multi-Campus", text)
    if "multi" in lower or "all" in lower:
        return ("All / Multi-Campus", "" if lower == "all / multi-campus" else text)
    if lower.startswith("pei") or "upei" in lower:
        return ("PEI", "" if lower == "pei" else text)
    if lower.startswith("nl"):
        return ("NL", "" if lower == "nl" else text)
    return ("General", text)

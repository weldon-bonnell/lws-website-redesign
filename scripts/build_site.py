"""MUN Faculty of Medicine Stratum-framed static HTML draft site builder (v0.1.1).

Compiles /content/pages/ into a realistic, mobile-first, view-only HTML preview in /dist/
replicating Memorial University Faculty of Medicine's official T4 Stratum frame
(Blue-2727 palette, official masthead, 7-tab top nav bar, breadcrumbs, left sidebar,
mobile sub-menu drawer, and institutional footer) while preserving all Phase 1 review
guardrails:
- <meta name="robots" content="noindex, nofollow"> + /dist/robots.txt
- Persistent top banner: LAYER 1 STRUCTURE PREVIEW (or LAYER 1.5 RIGHT-SIZING PREVIEW)
- Automatic MUN + LWS breadcrumbs (Levels 1-4)
- Authentic MUN left sidebar (#left-menu) + mobile drawer (#sub-menu), max 4 levels
- 100% mobile-first in-page child navigation on every parent hub
- Collapsible relocated page metadata box (Page ID, Legacy Breadcrumb, Audience Scope,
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

MUN_APP_CSS_URL = (
    "https://www.mun.ca/appinclude/stratum/css/app.css"
    "?id=1e97b2977f44bcf991289afb219a68f3&x-stratum-cacheable-asset=1"
)
MUN_BOTTOM_CSS_URL = (
    "https://www.mun.ca/appinclude/stratum/css/bottom.css"
    "?id=e616be2d43b46fe18b84d2afabaedf9e&x-stratum-cacheable-asset=1"
)
MUN_FOM_SITE_CSS_URL = (
    "https://www.mun.ca/appinclude/stratum-sites/production/medicine/facultyof/resources/css/site.css"
    "?id=1758887435&x-stratum-cacheable-asset=1"
)
MUN_MOBILE_LOGO_URL = (
    "https://www.mun.ca/appinclude/stratum/images/MUN_Logo_RGB.png"
    "?1e058e0f542b9b6d1b14a96c150cb0c6"
)
MUN_FAVICON_32_URL = "https://www.mun.ca/appinclude/stratum/favicon/favicon-32x32.png"
MUN_APPLE_TOUCH_URL = "https://www.mun.ca/appinclude/stratum/favicon/apple-touch-icon-180x180.png"

LAYER1_CSS = """/* LWS Redesign Draft Preview — Scoped Overrides on MUN FoM Stratum CSS (v0.1.1) */
:root {
  --lws-fom-blue: #307fe2;
  --lws-fom-blue-dark: #1f5ead;
  --lws-claret: #862633;
  --lws-claret-dark: #5e1a23;
  --lws-surface: #f7f8fa;
  --lws-surface-alt: #eef2f7;
  --lws-border: #d5dce4;
  --lws-text: #393939;
  --lws-text-muted: #596068;
  --lws-prio-bg: #fff4cc;
  --lws-prio-border: #c58b00;
  --lws-urgent-bg: #fdf2f4;
  --lws-radius: 4px;
  --lws-font-roman: "Avenir LT W01 55 Roman", "DejaVu Sans", Arial, Verdana, sans-serif;
  --lws-font-medium: "Avenir LT W01 65 Medium", "DejaVu Sans", Arial, Verdana, sans-serif;
  --lws-font-heavy: "Avenir LT W01 85 Heavy", "DejaVu Sans", Arial, Verdana, sans-serif;
  --lws-font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

/* Accessible focus rings & visually hidden skip link */
:where(a, button, summary, [tabindex="0"]):focus-visible {
  outline: 3px solid var(--lws-claret);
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
  z-index: 2000;
  background: #231f20;
  color: #ffffff !important;
  padding: 0.5rem 0.9rem;
  border-radius: var(--lws-radius);
  text-decoration: none;
  font-family: var(--lws-font-heavy);
  font-size: 14px;
}

/* Anchor MUN mobile absolute #menu cleanly below .preview-banner */
#outer-container {
  position: relative;
}

/* Non-live Draft Preview Ribbon (sits cleanly above MUN #masthead) */
.preview-banner {
  background: #231f20;
  color: #ffffff;
  font-family: var(--lws-font-roman);
  font-size: 13px;
  line-height: 1.4;
  padding: 8px 15px;
  border-bottom: 3px solid var(--lws-claret);
}
.preview-banner-inner {
  max-width: 1170px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  align-items: center;
  justify-content: space-between;
}
.preview-banner strong {
  font-family: var(--lws-font-heavy);
  letter-spacing: 0.02em;
  color: #ffffff;
}
.preview-banner a {
  color: #ffd9de;
  font-family: var(--lws-font-heavy);
  text-decoration: underline;
}
.preview-banner a:hover {
  color: #ffffff;
}

/* Ensure MUN header dropdowns & mobile curtain behave cleanly without jQuery */
#masthead-actions .dropdown.open > .dropdown-menu {
  display: block;
}
#masthead-curtain.collapsed {
  display: none;
}
#masthead-curtain:not(.collapsed) {
  display: block;
}
#masthead-curtain .masthead-subject.hidden {
  display: none !important;
}
#masthead-curtain .lws-curtain-links {
  list-style: none;
  margin: 10px 0 20px;
  padding: 0;
}
#masthead-curtain .lws-curtain-links li {
  margin: 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.18);
}
#masthead-curtain .lws-curtain-links a {
  display: block;
  padding: 10px 4px;
  color: #ffffff;
  font-family: var(--lws-font-medium);
  font-size: 16px;
  text-decoration: none;
}
#masthead-curtain .lws-curtain-links a:hover {
  text-decoration: underline;
}

/* Mobile #sub-menu drawer (MUN Blue-2727 bar under FACULTY OF MEDICINE) */
#sub-menu.collapse {
  display: none;
}
#sub-menu.collapse.in {
  display: block !important;
  padding-top: 8px;
  padding-bottom: 14px;
}
#sub-menu ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
#sub-menu ul ul {
  padding-left: 16px;
}
#sub-menu li a {
  display: block;
  padding: 8px 10px;
  color: #ffffff;
  font-family: var(--lws-font-medium);
  font-size: 15px;
  line-height: 1.35;
  text-decoration: none;
  border-bottom: 1px solid rgba(255, 255, 255, 0.16);
}
#sub-menu li a[aria-current="page"] {
  background: rgba(255, 255, 255, 0.18);
  font-family: var(--lws-font-heavy);
  border-left: 3px solid #ffffff;
  padding-left: 10px;
}
#site-title-mobile .sub-menu-button[aria-expanded="true"] .icon-chev-down {
  display: inline-block;
  transform: rotate(180deg);
}

/* Main Content Area & Authentic MUN Breadcrumbs */
#content {
  padding-bottom: 48px;
}
.breadcrumb-row {
  margin-bottom: 8px;
}
.breadcrumb-row .breadcrumb {
  margin-bottom: 12px;
}
#content-body {
  padding-top: 12px !important;
}
#content-body h1.page-title {
  font-family: var(--lws-font-heavy);
  font-size: 38px;
  line-height: 1.18;
  letter-spacing: -0.5px;
  margin: 0 0 14px;
  color: var(--lws-fom-blue);
}
.working-alt-note {
  margin: -6px 0 16px !important;
  font-family: var(--lws-font-roman);
  font-size: 14px !important;
  line-height: 1.45 !important;
  color: var(--lws-text-muted);
  font-style: italic;
}

/* Authentic MUN Left Sidebar (#left-menu) — up to 4 levels */
#left-menu {
  margin-top: 16px !important;
  padding-right: 12px;
}
#left-menu > ul > li > span.currentbranch0 > a {
  display: block;
  font-family: var(--lws-font-heavy);
  font-size: 16px;
  color: #231f20;
  padding: 0 0 10px;
  margin-bottom: 8px;
  border-bottom: 2px solid var(--lws-fom-blue);
}
#left-menu > ul > li > span.currentbranch0.active > a {
  color: var(--lws-fom-blue);
}
#left-menu > ul > li > ul.multilevel-linkul-0 {
  padding: 0 !important;
}
#left-menu ul.multilevel-linkul-0 li {
  border-bottom: 1px solid #eceff3;
}
#left-menu ul.multilevel-linkul-0 li:last-child {
  border-bottom: none;
}
#left-menu ul.multilevel-linkul-0 > li > a {
  font-family: var(--lws-font-heavy);
  font-size: 14px;
  padding: 9px 6px;
  line-height: 1.35;
}
#left-menu ul.multilevel-linkul-1 {
  padding: 0 0 6px 14px !important;
  border-left: 2px solid #e2e8f0;
  margin-left: 6px;
}
#left-menu ul.multilevel-linkul-1 > li {
  border-bottom: none;
}
#left-menu ul.multilevel-linkul-1 > li > a {
  font-family: var(--lws-font-medium);
  font-size: 13.5px;
  padding: 6px 6px;
  line-height: 1.35;
}
#left-menu ul.multilevel-linkul-2 {
  padding: 0 0 4px 14px !important;
  border-left: 2px solid #edf1f5;
  margin-left: 6px;
}
#left-menu ul.multilevel-linkul-2 > li {
  border-bottom: none;
}
#left-menu ul.multilevel-linkul-2 > li > a {
  font-family: var(--lws-font-roman);
  font-size: 13px;
  color: var(--lws-text-muted);
  padding: 5px 6px;
  line-height: 1.35;
}
#left-menu a[aria-current="page"] {
  color: var(--lws-fom-blue) !important;
  font-family: var(--lws-font-heavy) !important;
  background: #f0f6fe;
  border-left: 3px solid var(--lws-fom-blue);
  padding-left: 8px !important;
}

/* Collapsible Layer 1 Relocation Metadata Box */
details.l1-meta-bar {
  background: var(--lws-surface);
  border: 1px solid var(--lws-border);
  border-left: 4px solid var(--lws-claret);
  border-radius: var(--lws-radius);
  margin: 0 0 20px;
  font-family: var(--lws-font-roman);
  font-size: 13.5px;
}
details.l1-meta-bar > summary {
  list-style: none;
  cursor: pointer;
  padding: 9px 12px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  min-block-size: 40px;
  color: var(--lws-text);
}
details.l1-meta-bar > summary::-webkit-details-marker {
  display: none;
}
details.l1-meta-bar > summary:hover {
  background: var(--lws-surface-alt);
}
.l1-meta-toggle-label {
  font-family: var(--lws-font-heavy);
  font-size: 13px;
  color: var(--lws-claret-dark);
  margin-right: 4px;
}
.l1-meta-caret {
  margin-left: auto;
  font-family: var(--lws-font-medium);
  font-size: 12px;
  color: var(--lws-text-muted);
}
details.l1-meta-bar[open] .l1-meta-caret::before {
  content: "Hide details −";
}
details.l1-meta-bar:not([open]) .l1-meta-caret::before {
  content: "Show details +";
}
.l1-meta-body {
  padding: 10px 14px 12px;
  border-top: 1px solid var(--lws-border);
  background: #ffffff;
}
.l1-meta-row {
  margin: 4px 0 !important;
  font-size: 13.5px !important;
  line-height: 1.45 !important;
  color: var(--lws-text-muted);
}
.l1-meta-row strong {
  color: var(--lws-text);
  font-family: var(--lws-font-heavy);
}
.l1-meta-bar a {
  color: var(--lws-fom-blue-dark);
  text-decoration: underline;
  word-break: break-word;
}

.meta-pill {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 3px;
  font-family: var(--lws-font-medium);
  font-size: 12px;
  line-height: 1.3;
  border: 1px solid var(--lws-border);
  background: #ffffff;
  color: var(--lws-text);
}
.meta-pill-id {
  font-family: var(--lws-font-mono);
  background: #231f20;
  color: #ffffff;
  border-color: #231f20;
}
.meta-pill-prio {
  background: var(--lws-prio-bg);
  border-color: var(--lws-prio-border);
  color: #5c3d00;
}
.meta-pill-scope {
  background: #eaf3fd;
  border-color: #9dc2ef;
  color: #123c69;
}

/* Uncollapsed Urgent Callout (Homepage & Health and Well-Being) */
.urgent-callout {
  background: var(--lws-urgent-bg);
  border: 2px solid var(--lws-claret);
  border-radius: var(--lws-radius);
  padding: 14px 16px;
  margin: 0 0 22px;
}
.urgent-callout h2 {
  margin: 0 0 6px !important;
  font-family: var(--lws-font-heavy);
  font-size: 17px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: var(--lws-claret-dark);
}
.urgent-callout p {
  margin: 4px 0 !important;
  font-size: 14.5px !important;
  line-height: 1.5 !important;
}
.urgent-callout a {
  color: var(--lws-claret-dark);
  text-decoration: underline;
}

/* Mobile-First In-Page Child Navigation */
.child-nav-section {
  background: var(--lws-surface);
  border: 1px solid var(--lws-border);
  border-top: 3px solid var(--lws-fom-blue);
  border-radius: var(--lws-radius);
  padding: 16px;
  margin: 0 0 24px;
}
.child-nav-section h2 {
  margin: 0 0 12px !important;
  font-family: var(--lws-font-heavy);
  font-size: 17px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
}
.child-nav-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.child-nav-card {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 11px 13px;
  background: #ffffff;
  border: 1px solid var(--lws-border);
  border-radius: var(--lws-radius);
  min-block-size: 48px;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}
.child-nav-card:hover {
  border-color: var(--lws-fom-blue);
  background: #f5f9ff;
}
.child-nav-title {
  font-family: var(--lws-font-heavy);
  font-size: 14.5px;
  line-height: 1.3;
  color: var(--lws-fom-blue-dark);
  text-decoration: none;
}
.child-nav-title:hover {
  text-decoration: underline;
  color: var(--lws-fom-blue);
}
.child-nav-meta {
  font-family: var(--lws-font-roman);
  font-size: 12px;
  color: var(--lws-text-muted);
  line-height: 1.35;
}

/* Relocated Legacy Content inside MUN #sb-content-inside */
#sb-content-inside .legacy-content {
  font-family: var(--lws-font-roman);
  font-size: 16px;
  line-height: 1.6;
  color: var(--lws-text);
  padding-top: 4px;
}
#sb-content-inside .legacy-content p {
  font-size: 16px !important;
  line-height: 1.6 !important;
  margin: 0 0 14px;
}
#sb-content-inside .legacy-content h2 {
  font-family: var(--lws-font-heavy);
  font-size: 24px !important;
  line-height: 1.28 !important;
  letter-spacing: -0.2px !important;
  color: #231f20;
  margin: 26px 0 10px;
}
#sb-content-inside .legacy-content h3 {
  font-family: var(--lws-font-heavy);
  font-size: 20px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
  margin: 22px 0 8px;
}
#sb-content-inside .legacy-content h4,
#sb-content-inside .legacy-content h5,
#sb-content-inside .legacy-content h6 {
  font-family: var(--lws-font-heavy);
  font-size: 17px !important;
  line-height: 1.35 !important;
  letter-spacing: 0 !important;
  color: #231f20;
  margin: 18px 0 6px;
}
#sb-content-inside .legacy-content ul,
#sb-content-inside .legacy-content ol {
  margin: 0 0 14px;
  padding-left: 24px;
}
#sb-content-inside .legacy-content li {
  margin-bottom: 5px;
  font-size: 16px;
  line-height: 1.55;
}
#sb-content-inside .legacy-content a {
  color: var(--lws-fom-blue-dark);
  text-decoration: underline;
}
#sb-content-inside .legacy-content img {
  max-width: 100%;
  height: auto;
  display: inline-block;
}

.table-wrapper {
  overflow-x: auto;
  max-width: 100%;
  margin: 16px 0;
  border: 1px solid var(--lws-border);
  border-radius: var(--lws-radius);
}
.legacy-content table,
.audit-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  margin: 0;
}
.legacy-content th,
.legacy-content td,
.audit-table th,
.audit-table td {
  border: 1px solid var(--lws-border);
  padding: 8px 10px;
  text-align: left;
  vertical-align: top;
}
.legacy-content th,
.audit-table th {
  background: var(--lws-surface);
  font-family: var(--lws-font-heavy);
}

.hub-placeholder-note {
  background: var(--lws-surface);
  border: 1px dashed var(--lws-border);
  padding: 13px 16px;
  border-radius: var(--lws-radius);
  color: var(--lws-text-muted);
  font-size: 14.5px;
  margin-bottom: 20px;
}
.external-pointer-note {
  background: #f5f9ff;
  border: 1px solid #c5d9f2;
  border-radius: var(--lws-radius);
  padding: 14px 16px;
}

/* Layer 1.5 Single-Level (+) Accordions (FoM T4 Pattern) */
.accordion-group {
  margin: 24px 0;
}
.accordion-group-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 14px;
  border-bottom: 2px solid var(--lws-fom-blue);
  padding-bottom: 6px;
  margin-bottom: 10px;
}
.accordion-group-header h2 {
  margin: 0 !important;
  font-family: var(--lws-font-heavy);
  font-size: 20px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
}
.accordion-toggle-all {
  background: var(--lws-surface);
  border: 1px solid var(--lws-border);
  border-radius: var(--lws-radius);
  padding: 4px 10px;
  font-family: var(--lws-font-medium);
  font-size: 13px;
  color: var(--lws-text);
  cursor: pointer;
  min-block-size: 32px;
}
.accordion-toggle-all:hover {
  background: var(--lws-surface-alt);
}
.lws-accordion-item {
  border: 1px solid var(--lws-border);
  border-radius: var(--lws-radius);
  margin-bottom: 8px;
  background: #ffffff;
}
.lws-accordion-item > summary {
  list-style: none;
  cursor: pointer;
  padding: 11px 14px;
  font-family: var(--lws-font-heavy);
  font-size: 15px;
  color: var(--lws-text);
  background: var(--lws-surface);
  display: flex;
  align-items: center;
  gap: 10px;
  min-block-size: 44px;
}
.lws-accordion-item > summary::-webkit-details-marker {
  display: none;
}
.lws-accordion-item > summary::before {
  content: "+";
  display: inline-flex;
  align-items: center;
  justify-content: center;
  inline-size: 22px;
  block-size: 22px;
  flex-shrink: 0;
  border: 1px solid var(--lws-fom-blue);
  border-radius: 3px;
  color: var(--lws-fom-blue);
  font-family: var(--lws-font-heavy);
  font-size: 16px;
  line-height: 1;
}
.lws-accordion-item[open] > summary::before {
  content: "−";
  background: var(--lws-fom-blue);
  color: #ffffff;
}
.lws-accordion-item > summary:hover {
  background: var(--lws-surface-alt);
}
.accordion-summary-badges {
  margin-left: auto;
  display: inline-flex;
  gap: 6px;
  flex-wrap: wrap;
}
.accordion-panel {
  padding: 14px 16px 16px;
  border-top: 1px solid var(--lws-border);
}
.accordion-source-meta {
  font-size: 12.5px !important;
  line-height: 1.4 !important;
  color: var(--lws-text-muted);
  margin: 0 0 10px !important;
  padding-bottom: 7px;
  border-bottom: 1px dashed var(--lws-border);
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

/* Merged Static Prose Sections & Gap Placeholders */
.merged-prose-section {
  margin: 22px 0;
  padding-top: 14px;
  border-top: 1px solid var(--lws-border);
}
.merged-prose-section h2 {
  margin: 0 0 8px !important;
  font-family: var(--lws-font-heavy);
  font-size: 21px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
}
.gap-placeholder {
  background: #fffbeb;
  border: 2px dashed #b45309;
  border-radius: var(--lws-radius);
  padding: 14px 16px;
  margin: 16px 0;
}
.gap-placeholder-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.gap-placeholder h2 {
  margin: 0 !important;
  font-family: var(--lws-font-heavy);
  font-size: 17px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #78350f;
}
.gap-placeholder p {
  margin: 4px 0 0 !important;
  font-size: 14.5px !important;
  line-height: 1.5 !important;
  color: #451a03;
}

/* Mobile-First Lateral Cross-Links */
.cross-links-section {
  background: var(--lws-surface);
  border: 1px solid var(--lws-border);
  border-radius: var(--lws-radius);
  padding: 14px 16px;
  margin-top: 26px;
}
.cross-links-section h2 {
  margin: 0 0 8px !important;
  font-family: var(--lws-font-heavy);
  font-size: 16px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
}
.cross-links-list {
  margin: 0;
  padding-left: 20px;
}
.cross-links-list li {
  margin: 4px 0;
  font-size: 15px;
}
.cross-links-list a {
  color: var(--lws-fom-blue-dark);
  font-family: var(--lws-font-medium);
  text-decoration: underline;
}

/* Audit Dashboard Headings */
.audit-section-heading {
  font-family: var(--lws-font-heavy);
  font-size: 22px !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  color: #231f20;
  margin: 26px 0 10px;
}
.audit-summary-lead {
  font-size: 15.5px !important;
  line-height: 1.55 !important;
  margin: 0 0 18px !important;
}

/* Non-live preview notice inside MUN Footer */
.draft-footer-notice {
  margin-top: 14px;
  padding: 8px 12px;
  background: rgba(134, 38, 51, 0.2);
  border-left: 3px solid var(--lws-claret);
  color: #e5e7eb;
  font-size: 12.5px;
  line-height: 1.45;
}

@media (max-width: 991px) {
  #menu {
    position: static !important;
  }
  #masthead-curtain {
    margin-top: 0 !important;
  }
  #content-body h1.page-title {
    font-size: 30px;
  }
}

@media (max-width: 640px) {
  .child-nav-list {
    grid-template-columns: 1fr;
  }
}
"""

LAYER1_JS = """/* Accessible vanilla UI interactions for MUN FoM Stratum draft preview (v0.1.1) */
(function () {
  /* 1. MUN Masthead Jump-To & Log-In Dropdowns */
  var dropdownToggles = Array.prototype.slice.call(
    document.querySelectorAll('#masthead-actions [data-toggle="dropdown"]')
  );

  function closeAllDropdowns() {
    dropdownToggles.forEach(function (btn) {
      btn.setAttribute('aria-expanded', 'false');
      var parent = btn.closest('.dropdown');
      if (parent) parent.classList.remove('open');
    });
  }

  dropdownToggles.forEach(function (btn) {
    btn.addEventListener('click', function (event) {
      event.stopPropagation();
      var parent = btn.closest('.dropdown');
      if (!parent) return;
      var willOpen = !parent.classList.contains('open');
      closeAllDropdowns();
      if (willOpen) {
        parent.classList.add('open');
        btn.setAttribute('aria-expanded', 'true');
      }
    });
  });

  document.addEventListener('click', function (event) {
    if (!event.target.closest('#masthead-actions .dropdown')) {
      closeAllDropdowns();
    }
  });

  /* 2. MUN Mobile Sub-Menu Drawer (#sub-menu toggled from #site-title-mobile) */
  var subMenuBtn = document.querySelector('#site-title-mobile .sub-menu-button');
  var subMenu = document.getElementById('sub-menu');
  if (subMenuBtn && subMenu) {
    subMenuBtn.addEventListener('click', function () {
      var expanded = subMenuBtn.getAttribute('aria-expanded') === 'true';
      var next = !expanded;
      subMenuBtn.setAttribute('aria-expanded', String(next));
      subMenu.classList.toggle('in', next);
    });
  }

  /* 3. MUN Mobile Masthead Curtain (Search / Login / Audience / FoM Menu) */
  var curtain = document.getElementById('masthead-curtain');
  var curtainClose = document.getElementById('masthead-curtain-close');
  var curtainTriggers = Array.prototype.slice.call(
    document.querySelectorAll('.masthead-curtain-open')
  );
  var lastCurtainTrigger = null;

  function closeCurtain() {
    if (!curtain) return;
    curtain.classList.add('collapsed');
    curtain.querySelectorAll('.masthead-subject').forEach(function (sec) {
      sec.classList.add('hidden');
    });
    curtainTriggers.forEach(function (btn) {
      btn.setAttribute('aria-expanded', 'false');
    });
  }

  if (curtain) {
    curtainTriggers.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var targetSelector = btn.getAttribute('data-target');
        var targetPanel = targetSelector ? curtain.querySelector(targetSelector) : null;
        if (!targetPanel) return;
        var alreadyOpen =
          !curtain.classList.contains('collapsed') && !targetPanel.classList.contains('hidden');
        closeCurtain();
        if (!alreadyOpen) {
          curtain.classList.remove('collapsed');
          targetPanel.classList.remove('hidden');
          btn.setAttribute('aria-expanded', 'true');
          lastCurtainTrigger = btn;
        }
      });
    });

    if (curtainClose) {
      curtainClose.addEventListener('click', function () {
        closeCurtain();
        if (lastCurtainTrigger) lastCurtainTrigger.focus();
      });
    }
  }

  /* Global Escape key handler */
  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Escape') return;
    closeAllDropdowns();
    if (curtain && !curtain.classList.contains('collapsed')) {
      closeCurtain();
      if (lastCurtainTrigger) lastCurtainTrigger.focus();
    }
    if (subMenuBtn && subMenu && subMenuBtn.getAttribute('aria-expanded') === 'true') {
      subMenuBtn.setAttribute('aria-expanded', 'false');
      subMenu.classList.remove('in');
      subMenuBtn.focus();
    }
  });

  /* 4. Auto-open target single-level (+) accordion when linked via #acc-* hash */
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

  /* 5. Optional Expand All / Collapse All per accordion group */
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


def _render_lws_nav_tree_ul(
    current_path: str,
    by_path: dict[str, dict[str, Any]],
    children_by_parent: dict[str, list[dict[str, Any]]],
) -> str:
    """Build MUN T4 nested <ul> hierarchy (max 4 levels) shared by #left-menu and mobile #sub-menu."""
    current_page = by_path.get(current_path)
    active_paths = {p["new_draft_path"] for p in _ancestors_for_page(current_page, by_path)} if current_page else {"/"}

    def render_branch(parent_path: str, depth_idx: int) -> str:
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
            is_branch = c_path in active_paths
            aria_curr = ' aria-current="page"' if is_curr else ""
            label = html_lib.escape(child["title"])

            # Always show Themes (L2) and Topics (L3) of active Theme; show L4 children of active Topic
            show_children = False
            if level == 2 and (is_branch or current_path == "/"):
                show_children = True
            elif level == 3 and is_branch:
                show_children = True

            sub_html = render_branch(c_path, depth_idx + 1) if show_children else ""
            li_classes = [f"sidebar-level-{level}"]
            if is_curr:
                li_classes.append("active")
            link_html = f'<a href="{html_lib.escape(href)}"{aria_curr}>{label}</a>'
            if is_branch and sub_html:
                span_cls = f"currentbranch{depth_idx + 1}" + (" active" if is_curr else "")
                link_html = f'<span class="{span_cls}">{link_html}</span>'
            items.append(f'<li class="{" ".join(li_classes)}">{link_html}{sub_html}</li>')
        return f'<ul class="multilevel-linkul-{depth_idx}">' + "".join(items) + "</ul>"

    home_href = _rel_href(current_path, "/")
    home_curr = ' aria-current="page"' if current_path == "/" else ""
    root_span_cls = "currentbranch0 active" if current_path == "/" else "currentbranch0"
    return (
        "<ul>"
        "<li>"
        f'<span class="{root_span_cls}">'
        f'<a href="{html_lib.escape(home_href)}"{home_curr}>Learner Well-Being and Success</a>'
        "</span>"
        f"{render_branch('/', 0)}"
        "</li>"
        "</ul>"
    )


def _render_sidebar(
    current_path: str,
    by_path: dict[str, dict[str, Any]],
    children_by_parent: dict[str, list[dict[str, Any]]],
) -> str:
    """Render authentic MUN desktop left sidebar (#left-menu) inside col-md-4 col-md-pull-8."""
    tree_html = _render_lws_nav_tree_ul(current_path, by_path, children_by_parent)
    return (
        '<aside class="col-md-4 col-md-pull-8 hidden-sm hidden-xs" aria-label="LWS section">'
        f'<nav id="left-menu" aria-label="LWS sidebar">{tree_html}</nav>'
        "</aside>"
    )


def _render_breadcrumbs(
    page: dict[str, Any],
    by_path: dict[str, dict[str, Any]],
) -> str:
    """Render official MUN Faculty of Medicine ul.breadcrumb trail."""
    ancestors = _ancestors_for_page(page, by_path)
    items: list[str] = [
        '<li><a href="https://www.mun.ca/medicine/">'
        '<span aria-hidden="true" class="glyphicon glyphicon-home"></span>'
        '<span class="sr-only">Faculty of Medicine Home</span></a></li>',
        '<li><a href="https://www.mun.ca/medicine/administrative-departments/">Administrative Departments</a></li>',
    ]
    for idx, anc in enumerate(ancestors):
        title = html_lib.escape(
            "Learner Well-Being and Success" if anc["new_draft_path"] == "/" else anc["title"]
        )
        if idx == len(ancestors) - 1:
            items.append(f'<li aria-current="page">{title}</li>')
        else:
            href = _rel_href(page["new_draft_path"], anc["new_draft_path"])
            items.append(f'<li><a href="{html_lib.escape(href)}">{title}</a></li>')
    return (
        '<div class="row breadcrumb-row"><div class="col-md-12">'
        '<nav aria-label="Breadcrumb">'
        f'<ul class="breadcrumb">{"".join(items)}</ul>'
        "</nav></div></div>"
    )


def _render_metadata_bar(page: dict[str, Any]) -> str:
    """Render a compact, collapsible Layer 1 review metadata box on relocated legacy pages."""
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
        '<details class="l1-meta-bar">'
        "<summary>"
        '<span class="l1-meta-toggle-label">Review Metadata</span>'
        f'<span class="meta-pill meta-pill-id">{page_id}</span>'
        f'<span class="meta-pill meta-pill-scope">{scope_label}</span>'
        f"{prio_badge}"
        '<span class="l1-meta-caret" aria-hidden="true"></span>'
        "</summary>"
        '<div class="l1-meta-body">'
        f'<p class="l1-meta-row"><strong>Status:</strong> {status}</p>'
        f'<p class="l1-meta-row"><strong>Legacy Breadcrumb:</strong> {legacy_bc}</p>'
        f'<p class="l1-meta-row"><strong>Original Live MUN Page:</strong> {old_link_html}</p>'
        f"{dup_html}"
        "</div>"
        "</details>"
    )


def _render_child_nav(
    page: dict[str, Any],
    children: list[dict[str, Any]],
) -> str:
    """Render 100% mobile-first in-page navigation for every hub page."""
    if not children:
        return ""
    heading = (
        "Explore All 5 LWS Themes"
        if page["sidebar_level"] == 1
        else (
            f"Topics Under {html_lib.escape(page['title'])}"
            if page["sidebar_level"] == 2
            else f"Pages Under {html_lib.escape(page['title'])}"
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
            "<h2>Urgent Support &amp; Priority Pathways (Always Uncollapsed)</h2>"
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


def _render_mun_header() -> str:
    """Render the official Memorial University Faculty of Medicine Stratum top header."""
    return f"""  <header itemscope itemtype="https://schema.org/WPHeader">
    <div id="masthead-curtain" class="collapsed">
      <div class="container-fluid" id="masthead-curtain-close-wrapper">
        <div class="row">
          <div class="col-xs-12">
            <button type="button" id="masthead-curtain-close" class="pull-right masthead-curtain-close" aria-label="Close menu" title="Close">
              <span aria-hidden="true" class="icon-close"></span>
            </button>
          </div>
        </div>
      </div>
      <div id="masthead-curtain-content">
        <div class="hidden masthead-subject" id="search">
          <div class="container">
            <div class="row">
              <div class="masthead-item">
                <form action="https://www.mun.ca/main/search.php" id="mcs-search-form" method="get">
                  <div class="col-sm-12 col-md-offset-2 col-md-7">
                    <div class="search-container">
                      <label for="mcs-search-field" class="sr-only">Search Memorial University</label>
                      <input autocomplete="off" class="typeahead" id="mcs-search-field" name="q" placeholder="Search for..." type="text">
                    </div>
                  </div>
                  <div class="col-sm-12 col-md-2 center-search-button">
                    <button class="dropInnerButton search-btn" id="searchMUN" type="submit">Search</button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </div>
        <div class="hidden masthead-subject" id="login">
          <div class="container">
            <ul class="lws-curtain-links">
              <li><a href="https://my.mun.ca">my.mun.ca</a></li>
              <li><a href="https://online.mun.ca">Brightspace</a></li>
              <li><a href="https://my.mun.ca/student">Student Self-Service</a></li>
              <li><a href="https://my.mun.ca/employee">Employee Self-Service</a></li>
              <li><a href="https://www.mun.ca/its/services/email/">Email</a></li>
              <li><a href="https://www.mun.ca/iam/munlogin/">Other MUN Login Services</a></li>
            </ul>
          </div>
        </div>
        <div class="hidden masthead-subject" id="audience-menu">
          <div class="container">
            <ul class="lws-curtain-links">
              <li><a href="https://www.mun.ca/odae/">Alumni</a></li>
              <li><a href="https://www.mun.ca/main/working-at-memorial/">Faculty &amp; Staff</a></li>
              <li><a href="https://www.mun.ca/main/students/">Students</a></li>
              <li><a href="https://www.mun.ca/main/visitors/">Visitors</a></li>
            </ul>
          </div>
        </div>
        <div class="hidden masthead-subject" id="sitewide-menu">
          <div class="container">
            <ul class="lws-curtain-links">
              <li><a href="https://www.mun.ca/medicine/about-us/">About Us</a></li>
              <li><a href="https://www.mun.ca/medicine/future-learners/">Future Learners</a></li>
              <li><a href="https://www.mun.ca/medicine/current-learners/">Current Learners</a></li>
              <li><a href="https://www.mun.ca/medicine/disciplines-and-divisions/">Disciplines and Divisions</a></li>
              <li><a href="https://www.mun.ca/medicine/administrative-departments/">Administrative Departments</a></li>
              <li><a href="https://www.mun.ca/medicine/research/">Research</a></li>
              <li><a href="https://www.mun.ca/medicine/alumni/">Alumni</a></li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <div id="masthead">
      <div class="container">
        <div class="row">
          <div class="col-sm-2 col-md-6">
            <a aria-label="Memorial University" class="masthead-mun-logo" href="https://www.mun.ca/main/" title="Memorial University of Newfoundland">Memorial University</a>
          </div>
          <div class="col-sm-10 col-md-6">
            <div class="row">
              <div class="col-md-12">
                <div class="pull-right desktop-masthead-search" id="masthead-actions">
                  <form action="https://www.mun.ca/main/search.php" id="ms-search-form" method="get">
                    <label for="ms-replace-search-input" class="sr-only">Search Memorial University</label>
                    <input autocomplete="off" class="ms-repace typeahead" id="ms-replace-search-input" name="q" placeholder="SEARCH" type="text">
                    <button class="ms-replace" id="ms-search-btn" type="submit" aria-label="Search">
                      <span><span aria-hidden="true" class="icon icon-search"></span></span>
                    </button>
                  </form>
                  <div class="dropdown">
                    <button aria-expanded="false" aria-haspopup="true" class="ms-replace dropdown-toggle" data-toggle="dropdown" id="jump-to" type="button">
                      <span>Jump to</span>
                    </button>
                    <ul aria-labelledby="jump-to" class="ms-replace dropdown-menu dropdown-menu-right" id="jumpToMenu">
                      <li><a href="https://www.mun.ca/people_departments/a-z-listing/">A-Z Directory</a></li>
                      <li><a href="https://www.mun.ca/main/become-a-student/">Admissions</a></li>
                      <li><a href="https://www.mun.ca/university-calendar/">Calendar</a></li>
                      <li><a href="https://www.mun.ca/campus_map/">Campus Maps</a></li>
                      <li><a href="https://www.mun.ca/hr/careers/">Careers</a></li>
                      <li><a href="https://www.mun.ca/people_departments/faculties-and-schools/">Faculties and Schools</a></li>
                      <li><a href="https://www.mun.ca/international/">International</a></li>
                      <li><a href="https://www.library.mun.ca/">Libraries</a></li>
                      <li><a href="https://www.mun.ca/people_departments/">People and Departments</a></li>
                    </ul>
                  </div>
                  <div class="dropdown">
                    <button aria-expanded="false" aria-haspopup="true" class="ms-replace dropdown-toggle" data-toggle="dropdown" id="btn-login" type="button">
                      <span>Log<br>in</span>
                    </button>
                    <ul aria-labelledby="btn-login" class="ms-replace dropdown-menu dropdown-menu-right" id="loginMenu">
                      <li><a href="https://my.mun.ca">my.mun.ca</a></li>
                      <li><a href="https://online.mun.ca">Brightspace</a></li>
                      <li><a href="https://my.mun.ca/student">Student Self-Service</a></li>
                      <li><a href="https://my.mun.ca/employee">Employee Self-Service</a></li>
                      <li><a href="https://www.mun.ca/its/services/email/">Email</a></li>
                      <li><a href="https://www.mun.ca/iam/munlogin/">Other MUN Login Services</a></li>
                    </ul>
                  </div>
                </div>
              </div>
            </div>
            <div class="row">
              <div class="col-md-12">
                <nav id="masthead-nav" aria-label="Memorial University audiences">
                  <ul class="nav navbar-nav pull-right">
                    <li><a href="https://www.mun.ca/odae/"><span>Alumni</span></a></li>
                    <li><a href="https://www.mun.ca/main/working-at-memorial/"><span>Faculty &amp; Staff</span></a></li>
                    <li><a href="https://www.mun.ca/main/students/"><span>Students</span></a></li>
                    <li><a href="https://www.mun.ca/main/visitors/"><span>Visitors</span></a></li>
                  </ul>
                </nav>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="site-title hidden-sm hidden-xs" id="site-title-desktop">
      <div class="container">
        <div class="row">
          <div class="col-md-12">
            <h1><a class="t4-site-root" href="https://www.mun.ca/medicine/">Faculty of Medicine</a></h1>
          </div>
        </div>
      </div>
    </div>

    <div id="menu">
      <nav class="navbar" aria-label="Faculty of Medicine primary">
        <div class="container">
          <div class="navbar-header">
            <div class="pull-left">
              <a href="https://www.mun.ca/main/">
                <img class="mobile-mun-logo" src="{MUN_MOBILE_LOGO_URL}" alt="Memorial University">
              </a>
            </div>
            <div class="pull-right m-actions">
              <button aria-label="Login" aria-expanded="false" class="masthead-curtain-open" data-target="#login" title="Login" type="button">
                <span class="text-btn">Login</span>
              </button>
              <button aria-label="Audience Menu" aria-expanded="false" class="masthead-curtain-open" data-target="#audience-menu" title="Audience" type="button">
                <span aria-hidden="true" class="icon-user"></span>
              </button>
              <button aria-label="Search" aria-expanded="false" class="masthead-curtain-open site-search" data-target="#search" title="Search" type="button">
                <span aria-hidden="true" class="icon-search"></span>
              </button>
              <button aria-label="Toggle Faculty of Medicine menu" aria-expanded="false" class="masthead-curtain-open navbar-toggle" data-target="#sitewide-menu" type="button">
                <span aria-hidden="true" class="icon-lines"></span>
              </button>
            </div>
          </div>
          <div class="collapse navbar-collapse" id="top-menu">
            <ul>
              <li><a href="https://www.mun.ca/medicine/about-us/">About Us</a></li>
              <li><a href="https://www.mun.ca/medicine/future-learners/">Future Learners</a></li>
              <li><a href="https://www.mun.ca/medicine/current-learners/">Current Learners</a></li>
              <li><a href="https://www.mun.ca/medicine/disciplines-and-divisions/">Disciplines and Divisions</a></li>
              <li><span class="currentbranch0"><a href="https://www.mun.ca/medicine/administrative-departments/">Administrative Departments</a></span></li>
              <li><a href="https://www.mun.ca/medicine/research/">Research</a></li>
              <li><a href="https://www.mun.ca/medicine/alumni/">Alumni</a></li>
            </ul>
          </div>
        </div>
      </nav>
    </div>

    <div class="site-title visible-sm visible-xs" id="site-title-mobile">
      <div class="container">
        <div class="row">
          <div class="col-xs-10">
            <h1><a class="t4-site-root" href="https://www.mun.ca/medicine/">Faculty of Medicine</a></h1>
          </div>
          <div class="col-xs-2">
            <button aria-label="Toggle LWS section navigation" aria-expanded="false" aria-controls="sub-menu" class="btn sub-menu-button pull-right" data-target="#sub-menu" data-toggle="collapse" style="padding: 15px 5px 15px 0;" type="button">
              <span aria-hidden="true" class="icon-chev-down" style="color: white;"></span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </header>"""


def _render_mun_footer(footer_ver: str) -> str:
    """Render the official Memorial University Stratum footer with non-live preview notice."""
    return f"""  <footer id="footer" itemscope itemtype="https://schema.org/WPFooter">
    <div class="container">
      <div class="row">
        <div class="col-sm-6">
          <div id="footer-mun-logo"></div>
          <div id="footer-tag-line">
            <p>Newfoundland and Labrador's University</p>
          </div>
          <div>
            <ul class="footer-social-media">
              <li><a class="icon-footer-facebook" href="https://www.facebook.com/MemorialUniversity" rel="noreferrer noopener" target="_blank"><span class="label">Facebook</span></a></li>
              <li><a class="icon-footer-instagram" href="https://www.instagram.com/memorialuniversity/" rel="noreferrer noopener" target="_blank"><span class="label">Instagram</span></a></li>
              <li><a class="icon-footer-youtube" href="https://www.youtube.com/user/MemorialUVideos" rel="noreferrer noopener" target="_blank"><span class="label">YouTube</span></a></li>
              <li><a class="icon-footer-linkedin" href="https://www.linkedin.com/school/memorial-university-of-newfoundland/" rel="noreferrer noopener" target="_blank"><span class="label">LinkedIn</span></a></li>
              <li><a class="icon-footer-tiktok" href="https://www.tiktok.com/@memorialu?lang=en" rel="noreferrer noopener" target="_blank"><span class="label">TikTok</span></a></li>
            </ul>
            <hr>
            <div id="lands-statement">
              <p>We acknowledge that the lands on which Memorial University's campuses are situated are in the traditional territories of diverse Indigenous groups, and we acknowledge with respect the diverse histories and cultures of the Beothuk, Mi'kmaq, Innu, and Inuit of this province.</p>
            </div>
          </div>
        </div>
        <div class="col-sm-6">
          <hr>
          <ul class="footer-links">
            <li><a href="https://www.mun.ca/people_departments/a-z-listing/"><span>A-Z Directory</span></a></li>
            <li><a href="https://www.mun.ca/main/accessibility/"><span>Accessibility</span></a></li>
            <li><a href="https://www.mun.ca/hr/careers/"><span>Careers</span></a></li>
            <li><a href="https://www.mun.ca/people_departments/"><span>Contact</span></a></li>
            <li><a href="https://www.mun.ca/emergency/"><span>Emergency</span></a></li>
            <li><a href="https://www.mun.ca/iap/"><span>Privacy</span></a></li>
            <li><a href="https://www.mun.ca/feedback/"><span>Web Feedback</span></a></li>
          </ul>
          <hr>
          <div class="draft-footer-notice" role="note">
            NON-LIVE DRAFT PREVIEW ({footer_ver}). Replicated Memorial University Faculty of Medicine Stratum frame for internal LWS redesign review only.
          </div>
        </div>
      </div>
      <div id="footer-links-bottom">
        <div class="row">
          <div class="col-sm-12">
            <ul class="extra-links">
              <li><a class="hideSiteMapLink" href="https://www.mun.ca/medicine/site-map/">Site Map</a></li>
            </ul>
          </div>
        </div>
        <div class="row">
          <div class="col-sm-6">
            <div class="copyright">
              <a href="https://www.mun.ca/copyright/website_copyright.php">Copyright @2026 Memorial University of Newfoundland.</a>
            </div>
          </div>
          <div class="col-sm-6">
            <div class="copyright-place">
              <a href="https://www.google.com/maps/search/Newfoundland+and+Labrador+Canada" target="_blank" rel="noreferrer noopener">Newfoundland and Labrador, Canada.</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  </footer>"""


def _render_html_shell(
    *,
    title: str,
    current_path: str,
    breadcrumb_html: str,
    sidebar_html: str,
    mobile_menu_html: str,
    page_heading_html: str,
    main_html: str,
    stage: str = "layer1",
) -> str:
    css_href = _rel_asset(current_path, "assets/layer1.css")
    js_href = _rel_asset(current_path, "assets/layer1.js")
    audit_href = _rel_href(current_path, "/_audit/")
    safe_title = html_lib.escape(title)

    if stage == "layer1.5":
        banner_strong = "LAYER 1.5 RIGHT-SIZING PREVIEW (v0.2) — Subpages, Single-Level (+) Accordions &amp; Gap Audit"
        banner_sub = "(Non-live draft in MUN FoM frame)"
        audit_label = "Layer 1.5 Audit, Redirect Map &amp; Gap Report"
        title_suffix = "Faculty of Medicine | Memorial University (LWS Layer 1.5 Draft)"
        footer_ver = "v0.2 · Phase 1, Layer 1.5"
    else:
        banner_strong = "LAYER 1 STRUCTURE PREVIEW — 1-to-1 Content Relocation Only"
        banner_sub = "(Non-live draft in MUN FoM frame)"
        audit_label = "Review Summary &amp; Priority Decisions (P-01–P-10)"
        title_suffix = "Faculty of Medicine | Memorial University (LWS Layer 1 Draft)"
        footer_ver = "v0.1.1 · Phase 1, Layer 1"

    return f"""<!DOCTYPE html>
<html lang="en-CA">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>{safe_title} | {title_suffix}</title>
  <link rel="icon" type="image/png" sizes="32x32" href="{MUN_FAVICON_32_URL}">
  <link rel="apple-touch-icon" sizes="180x180" href="{MUN_APPLE_TOUCH_URL}">
  <link rel="stylesheet" href="{MUN_APP_CSS_URL}">
  <link rel="stylesheet" href="{MUN_BOTTOM_CSS_URL}">
  <link rel="stylesheet" href="{MUN_FOM_SITE_CSS_URL}">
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
  <div id="outer-container" class="Blue-2727 production-medicine-facultyof nowebp number-of-menu-items-7">
{_render_mun_header()}
    <div id="mobile-menu-container">
      <div class="container">
        <div class="row">
          <nav class="sub-menu col-sm-12 collapse" id="sub-menu" aria-label="LWS mobile section">
            {mobile_menu_html}
          </nav>
        </div>
      </div>
    </div>
    <div id="content">
      <div class="container">
        {breadcrumb_html}
        <div class="row">
          <div class="col-md-7 col-md-offset-1 col-md-push-4">
            <div id="content-body">
              {page_heading_html}
              <main id="main-content" tabindex="-1">
                <div id="sb-content-inside">
                  <div class="memorial-basic-content">
                    {main_html}
                  </div>
                </div>
              </main>
            </div>
          </div>
          {sidebar_html}
        </div>
      </div>
    </div>
{_render_mun_footer(footer_ver)}
  </div>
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
            '<h2 class="audit-section-heading">Internal MarComm Coverage Gap Audit (Master Spec Section 6)</h2>'
            f'<p class="audit-summary-lead"><strong>{gap_summary["covered_count"]}</strong> Covered · '
            f'<strong>{gap_summary["missing_count"]}</strong> Missing placeholders inserted '
            f'(<code>[LWS TO CONFIRM: Missing content]</code>).</p>'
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
            f'<h2 class="audit-section-heading">Layer 1.5 Redirect &amp; Disposition Highlights ({len(redirect_rows)} total legacy URLs in <code>data/redirect_map.csv</code>)</h2>'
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
    page_heading_html = f'<h1 class="page-title">{heading_title}</h1>'
    main_html = (
        f'<p class="audit-summary-lead"><strong>Active Pages in Draft Tree (Levels 1–4):</strong> {len(pages)} '
        f"(<strong>{len(relocated)}</strong> relocated legacy pages/elements, "
        f"<strong>{folded_count}</strong> items folded into single-level <code>(+)</code> accordions, "
        f"<strong>{len(retired_only)}</strong> pages retired with redirects, "
        f"<strong>{len(dups)}</strong> duplicate legacy sidebar pointers deduplicated, "
        f"<strong>{len(triage)}</strong> auto-discovered triage pages).</p>"
        f"{gap_html}"
        f"{redirect_html}"
        '<h2 class="audit-section-heading">10 Priority Structural Decisions (P-01 to P-10)</h2>'
        '<div class="table-wrapper" tabindex="0" role="region" aria-label="Priority structural decisions">'
        '<table class="audit-table">'
        "<thead><tr><th scope='col'>ID</th><th scope='col'>Decision Topic</th>"
        "<th scope='col'>New Draft Page</th><th scope='col'>Old Live URL</th>"
        "<th scope='col'>Proposed Merged Strawman</th></tr></thead>"
        f"<tbody>{''.join(prio_rows)}</tbody></table></div>"
        '<h2 class="audit-section-heading">Deduplicated Legacy Sidebar Links</h2>'
        f"<ul>{dup_items}</ul>"
        '<h2 class="audit-section-heading">Auto-Discovered Pages Requiring Triage</h2>'
        f"<ul>{triage_items}</ul>"
    )
    bc_html = (
        '<div class="row breadcrumb-row"><div class="col-md-12">'
        '<nav aria-label="Breadcrumb"><ul class="breadcrumb">'
        '<li><a href="https://www.mun.ca/medicine/">'
        '<span aria-hidden="true" class="glyphicon glyphicon-home"></span>'
        '<span class="sr-only">Faculty of Medicine Home</span></a></li>'
        '<li><a href="https://www.mun.ca/medicine/administrative-departments/">Administrative Departments</a></li>'
        f'<li><a href="{html_lib.escape(_rel_href(audit_path, "/"))}">Learner Well-Being and Success</a></li>'
        '<li aria-current="page">Review &amp; Audit Summary</li>'
        "</ul></nav></div></div>"
    )
    sidebar_html = _render_sidebar(audit_path, by_path, children_by_parent)
    mobile_menu_html = _render_lws_nav_tree_ul(audit_path, by_path, children_by_parent)
    return _render_html_shell(
        title="Review & Audit Summary",
        current_path=audit_path,
        breadcrumb_html=bc_html,
        sidebar_html=sidebar_html,
        mobile_menu_html=mobile_menu_html,
        page_heading_html=page_heading_html,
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
    """Compile structured /content/pages/ data into /dist/ MUN-framed static HTML."""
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

        page_heading_html = (
            f'<h1 class="page-title">{html_lib.escape(page["title"])}</h1>'
            f"{alt_html}"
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

        main_html = meta_html + urgent_html + child_nav_html + "".join(body_parts)
        breadcrumb_html = _render_breadcrumbs(page, by_path)
        sidebar_html = _render_sidebar(draft_path, by_path, children_by_parent)
        mobile_menu_html = _render_lws_nav_tree_ul(draft_path, by_path, children_by_parent)

        full_html = _render_html_shell(
            title=page["title"],
            current_path=draft_path,
            breadcrumb_html=breadcrumb_html,
            sidebar_html=sidebar_html,
            mobile_menu_html=mobile_menu_html,
            page_heading_html=page_heading_html,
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
    parser = argparse.ArgumentParser(description="Build MUN FoM-framed Layer 1 static site into /dist/.")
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
    print(f"Built {html_count} MUN FoM-framed HTML pages into {out}/ (noindex, nofollow enabled).")


if __name__ == "__main__":
    main()

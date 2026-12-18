# Development Log — LWS Website Redesign

## 2026-12-17 — Phase 1, Layer 1 (`v0.1.0`) Complete

- **Environment:** Initialized Python 3.12 `.venv` with minimal pinned dependencies (`requests`, `beautifulsoup4`, `openpyxl`) in `requirements.txt`.
- **Step 1 — Offline Legacy Snapshot (`/legacy_snapshot/`):**
  - Built `scripts/common.py` and `scripts/scrape_legacy.py` (`v0.1.0`) tailored to MUN T4's real DOM (`<h1 class="page-title">`, `ul.breadcrumb`, `#sb-content-inside`, `#left-menu`).
  - Crawled **97 live internal LWS HTML pages** with **0 HTTP errors or external redirects**, saving deterministic JSON + Git-diffable Markdown snapshots.
  - Automatically detected **4 sidebar occurrences** of `Physician Shadowing` (deduplicated to 1 canonical page + 3 `Duplicate Menu Link` rows) and **6 external/cross-unit sidebar pointers** (`Mentorship`, `Professionalism & Mistreatment`, `Policies & Procedures`, `MUNMed Events Calendar`, `Student Life Events`, `Campus Events`) preserved without crawling outside the LWS subtree.
- **Step 2 — 1-to-1 Relocation (`/content/pages/`):**
  - Built declarative `data/layer1_mapping_rules.json` and `scripts/map_layer1.py` (`v0.1.0`).
  - Mapped **112 canonical pages** across Levels 1–4 (`1` Home, `5` Themes, `19` merged Level 3 Topics, `87` Level 4 subpages; **0** Level 5 violations, **0** URL-unsafe slugs, **0** auto-discovered triage misses).
  - Flattened legacy 5-level folders (`Phase 1–4`, `Well-Being Initiatives`, `For Distressed Learners`, `Med 8999`, `CaRMS Documents`, `Interviews`) to Level 4 while preserving intact legacy copy, full `legacy_breadcrumb`, and normalized `audience_scope`.
- **Step 3 — Dual-Link Layer 1 Tracker (`/data/`):**
  - Built `scripts/generate_tracker.py` (`v0.1.0`), exporting `data/site_map_tracker.csv` (115 rows) and Google Sheets-ready 3-tab `data/LWS_Layer1_Restructuring_Review.xlsx` (`START HERE - Priority Decisions`, `Full Legacy Tracker (Old-New)`, `Theme Roll-Up & Gap Check`) with native dropdown validations and clickable URLs.
- **Step 4 — Wireframe-Plain Layer 1 Draft Site (`/dist/`):**
  - Built `scripts/build_site.py` and `scripts/run_layer1_pipeline.py` (`v0.1.0`).
  - Generated **113 responsive HTML pages** (112 canonical pages + `/_audit/index.html`) + `robots.txt` (`Disallow: /`).
  - Verified: **12/12 unit & integration tests passing**, **0 broken relative links**, **0 missing `noindex, nofollow` tags**, **0 missing preview banners**, 100% mobile-first in-page child navigation on every parent hub, and metadata bars on all relocated pages.
- **Next Gate:** Team Layer 1 review (`v0.1`) via Google Sheets + draft preview -> Gate 2 (Layer 1.5 Right-Sizing, `v0.2`).

## 2026-12-17 — Phase 1, Layer 1.5 (`v0.2.0`) Complete

- **New Layer 1.5 Engine & Config:**
  - Added `data/layer1_5_config.json`, `data/marcomm_gap_checklist.json`, `scripts/apply_layer1_5.py`, `scripts/audit_gaps.py`, and `scripts/run_layer1_5_pipeline.py` (`v0.2.0`).
  - Supports reading approved moves, confirmed Theme/Topic labels, and right-sizing decisions directly from `data/site_map_tracker.csv` or an exported Google Sheets `.xlsx`.
  - Enforces hard safety guardrails blocking collapse/retirement of urgent/crisis pages (`For Distressed Learners`) and Level 3 `Mistreatment`, plus enforces strictly single-level `(+)` accordions (flattening any inner `<details>`).
- **iCloud Duplicate Hardening:**
  - Hardened `write_content_files()` / `load_content_files()` in `scripts/map_layer1.py` to overwrite in place and strip/ignore macOS iCloud `* 2.json` conflict copies (`0` remaining).
- **Right-Sizing Results (`v0.2` Proposed Baseline — Fully Editable via `site_map_tracker.csv`):**
  - Right-sized **112** Layer 1 pages into **50 active pages** (`1` Home, `5` Themes, `19` Topics, `25` dedicated Level 4 subpages), **52** folded single-level `(+)` accordion items grouped under static/audience headings, **3** merged parent prose sections, and **7** retired pages (`62` standalone JSONs safely archived in `/content/retired/`).
  - Generated `data/redirect_map.csv` (**109** legacy URL mappings, preserving Admissions external-link alerts for *Cost of Medical School* and *Registration*).
  - Completed internal MarComm Section 6 coverage audit: **6** covered, **11** missing `[LWS TO CONFIRM: Missing content — ...]` placeholders inserted under clean public headings and documented in `data/layer1_5_gap_report.md`.
- **Verification:**
  - **13/13** TDD unit & integration tests passing (`tests/test_layer1_5.py` + Layer 1 suite).
  - Live `dist/` audit (**51** HTML pages): **0** broken relative links, **0** broken `#acc-*`/`#sec-*`/`#gap-*` fragments, **0** nested `<details>`, **0** missing `noindex, nofollow` tags, **0** missing Layer 1.5 banners; idempotent re-run from synced `data/site_map_tracker.csv` confirmed.
- **Next Gate:** Team Layer 1.5 review on `v0.2` preview & `site_map_tracker.csv` -> Gate 3 (Layer 3 Pre-Populated Theme Docs, `v0.3`).

## 2026-12-17 — GitHub Version Control & Live Layer 1 (`v0.1`) GitHub Pages Hosting

- **Reset Active Draft to Clean Layer 1 (`v0.1`) for Gate 1 Team Review:**
  - Rebuilt clean `v0.1` baseline (`112` canonical pages in `/content/pages/`, `115` tracker rows in `data/site_map_tracker.csv` and `data/LWS_Layer1_Restructuring_Review.xlsx`, `113` HTML pages in `/dist/` with `.nojekyll` and `robots.txt`) using `--base-url https://weldon-bonnell.github.io/lws-website-redesign`.
  - Kept all Layer 1.5 (`v0.2`) scripts and configs (`apply_layer1_5.py`, `audit_gaps.py`, `run_layer1_5_pipeline.py`, `layer1_5_config.json`, `marcomm_gap_checklist.json`, `tests/test_layer1_5.py`) committed in the repository so Gate 2 can be executed immediately after Layer 1 review closes.
- **GitHub Repository & Automated Pages Deployment:**
  - Initialized Git (`main`), tagged `v0.1`, and created public GitHub repository `https://github.com/weldon-bonnell/lws-website-redesign` (internal planning specs in `/docs/` kept local-only via `.gitignore`).
  - Added `.github/workflows/deploy-pages.yml` to run all 13 automated tests, build `/dist/`, and deploy to GitHub Pages automatically on every push to `main`.
  - Verified live GitHub Pages deployment (`HTTP 200`, `noindex, nofollow`, `LAYER 1 STRUCTURE PREVIEW` banner, and `robots.txt` `Disallow: /`) at `https://weldon-bonnell.github.io/lws-website-redesign/` and `/_audit/`.
- **Current Status:** Active in **Phase 1 — Gate 1 (Layer 1 Review)**; colleagues reviewing live `v0.1` preview + Google Sheets workbook (`LWS_Layer1_Restructuring_Review.xlsx`).

## 2026-12-17 — MUN Faculty of Medicine Stratum Chrome Replication (`v0.1.1`)

- **Replicated Official MUN FoM Stratum Frame (`scripts/build_site.py` `v0.1.1`):**
  - Linked live MUN Stratum stylesheets (`app.css`, `bottom.css`, and Faculty of Medicine `site.css` — with CORS-enabled `.woff2` Avenir, Icomoon, Glyphicons, and FontAwesome fonts) and favicons directly from `www.mun.ca` so the draft preview matches Memorial's live Faculty of Medicine appearance without redistributing licensed commercial fonts into a public repo.
  - Replicated `#outer-container.Blue-2727.production-medicine-facultyof.nowebp.number-of-menu-items-7`, `#masthead` (Memorial crest + tagline, search, interactive `Jump to` and `Log in` dropdowns, utility links), `#site-title-desktop` / `#site-title-mobile` (`FACULTY OF MEDICINE`), 7-tab `#top-menu` (`Administrative Departments` active white tab, all absolute `https://www.mun.ca/...` URLs), `ul.breadcrumb` (Faculty of Medicine home icon + Administrative Departments + LWS + dynamic draft trail), Bootstrap 3 `#content-body` + `#left-menu` 2-column layout, `#sub-menu` mobile drawer, and `#footer` (Memorial logo, Land Acknowledgement, institutional links, and non-live preview notice).
  - Converted the Layer 1 review metadata bar (`details.l1-meta-bar`) to be collapsible (collapsed by default) so reviewers get an uncluttered preview while still accessing Page ID, Audience Scope, Priority Flag, Legacy Breadcrumb, and the Original Live MUN link in one click.
  - Replaced MUN's Stratum jQuery bundle with lightweight accessible vanilla JS (`assets/layer1.js`) for masthead dropdowns, mobile curtain/sub-menu toggles, Escape dismissal, and Layer 1.5 accordions.
- **Verification:**
  - **13/13** automated unit & integration tests passing (including new MUN FoM chrome and collapsible metadata assertions in `tests/test_tracker_and_build.py`).
  - Full `dist/` audit across all **113** built HTML pages: **0** broken relative links, **0** missing `noindex, nofollow` tags, **0** nested `<details>`, **0** root-relative `/medicine/` links.
  - Browser visual QA verified desktop (`1280×900`) and mobile (`390×844`) viewports — caught and resolved mobile `#menu` absolute-positioning overlap with `.preview-banner` / `#site-title-mobile` so all header layers stack cleanly with zero overlap or horizontal overflow.
- **Deployment:** Pushed to GitHub `main` (`v0.1.1`), triggering automatic GitHub Pages deployment at `https://weldon-bonnell.github.io/lws-website-redesign/`.

## 2026-12-17 — Top-Level FoM Placement & Admissions-Style Sidebar (`v0.1.2`)

- **Top-Level Faculty of Medicine Unit Pattern (matching `/medicine/admissions/`):**
  - Removed the active highlight on `Administrative Departments` in `#top-menu` so all 7 Faculty of Medicine tabs remain uniform blue, matching how top-level FoM folders like Admissions appear.
  - Updated `ul.breadcrumb` on all 113 pages (including `/_audit/`) to start directly at Faculty of Medicine Home (`🏠`) → `Learner Well-Being and Success` → `[Theme]` → `[Topic]` → `[Subpage]` (removing `Administrative Departments`).
  - Removed `Learner Well-Being and Success` from the top level of `#left-menu` and `#sub-menu` so navigation starts directly with the **5 LWS Themes** (`Community`, `Academics and Well-Being`, `Career Development`, `Finances and Funding`, `About`), collapsed to the 5 Themes on LWS Home and expanding the active Theme → Topic → Subpage branch as you navigate.
- **Authentic MUN Faculty of Medicine Sidebar Styling:**
  - Replaced boxed/bordered sidebar styling with Memorial's native Faculty of Medicine `#left-menu` aesthetic (clean 18px Avenir Medium top-level links, 16px/15px nested links with 20px indentation, bold `#307fe2` active highlight, aligned flush with `h1.page-title`).
  - Clarified metadata priority pills (`Priority Decision: P-01`–`P-10` vs. `Review Priority: Standard`).
- **Verification & Deployment:**
  - **13/13** automated tests passing (updated `tests/test_tracker_and_build.py` to assert top-level FoM breadcrumbs, non-highlighted `Administrative Departments`, and 5-Theme top-level sidebar).
  - Browser visual QA confirmed exact H1/sidebar baseline alignment (`y: 310.34px`), 20px nested indentation, and clean collapsed metadata pill on desktop.
  - Committed and tagged `v0.1.2` on `main`, auto-deploying to `https://weldon-bonnell.github.io/lws-website-redesign/`.

## 2026-12-17 — Simplified Collapsible Metadata Header (`v0.1.3`)

- **Metadata Bar Cleanup (`scripts/build_site.py`):**
  - Removed the Priority Decision pill and Audience Scope blue pill from the page-top collapsible `details.l1-meta-bar` summary (leaving just `Review Metadata`, `Page ID`, and `Show details +`), while retaining full Priority and Audience Scope metadata in `data/site_map_tracker.csv`, the Google Sheet review workbook, and `/_audit/`.
  - Updated `tests/test_tracker_and_build.py` (**13/13** passing) and pushed `v0.1.3` to GitHub `main` for automated Pages deployment.

## 2026-12-17 — Streamlined Layer 1 Review Workbook (v2) & Draft Workflow Rules

- **Streamlined Per-Legacy-Section Review Sheet (`scripts/generate_review_sheet_v2.py` `v0.1.0`):**
  - Built `data/LWS_Layer1_Review_v2.xlsx` organized into **10 tabs**: `Overview` + 9 original live website categories (`Career Advising`, `Well-Being`, `New Learners`, `Financial Guidance`, `Research & Policies`, `Interest Groups`, `News & Events`, `About Us`, `Homepage & Other`).
  - Eliminated exposed raw URLs using short clickable `=HYPERLINK(url, title)` formulas for both Current (Live MUN) and Proposed (Draft Preview) pages, preserved sort-safe hierarchy columns (`Current Section`, `Current Folder / Sub-Section`, `Proposed Theme`, `Proposed Topic`), and removed Priority Decision (`P-01`–`P-10`) and MarComm Gap Check clutter.
  - Uploaded to `wbonnell@mun.ca` Drive (`LWS Website Redesign` folder) as a new Google Sheet (`LWS Website Redesign — Layer 1 Page Mapping (v2 Draft)`, keeping v1 intact alongside it for comparison) and verified clickable links via `gsheets`.
- **Workspace Conventions (`AGENTS.md`) & Local Drafts (`/docs/drafts/`):**
  - Added working convention in `AGENTS.md` to keep email drafts and long documents out of chat (saved as local-only Markdown under `/docs/drafts/`).
  - Saved revised email draft to Jill and Charlotte at `docs/drafts/email_jill_charlotte_lws_redesign_proposal.md`.
- **Verification:** **14/14** unit and integration tests passing (`tests/test_review_sheet_v2.py` + existing suite).

## 2026-12-17 — Omit Redundant Child-Nav Box, 6-Column Chevron Sheet & Decision Log (`v0.1.4`)

- **Layer 1 Preview Cleanup (`scripts/build_site.py` `v0.1.4`):**
  - Removed the in-page `.child-nav-section` ("Topics Under ..." / "Pages Under ...") box below the metadata bar since the authentic MUN left sidebar already displays child navigation cleanly on desktop (tradeoff for mobile hub discoverability logged in `docs/decision_and_change_log.md` for Phase 1 Layer 3 / Phase 2).
- **Ultra-Scannable 6-Column Layer 1 Review Workbook (`scripts/generate_review_sheet_v2.py` `v0.2.0`):**
  - Consolidated each original-section tab into 6 clean columns (`Current Page`, `Proposed New Location`, `Decision`, `Suggested New Location`, `Reviewer Notes`, `Page ID`) using clickable chevron-separated paths (`Phase 3 › CaRMS Documents › Personal Letter` → `Career Development › CaRMS › Personal Letter`), removing the redundant `Current Section` column and `"v2 Draft"` title suffix.
  - Timestamp-archived previous Drive sheets and uploaded the clean active sheet (`LWS Website Redesign — Layer 1 Page Mapping`) to `wbonnell@mun.ca` Drive (`LWS Website Redesign` folder).
- **Decision Log & Conventions (`AGENTS.md`, `docs/decision_and_change_log.md`):**
  - Created running decision/rationale/critique log at `docs/decision_and_change_log.md` (local-only) and added both Decision Log and clean Drive timestamp-archiving rules to `AGENTS.md`.
- **Verification & Deployment:** **14/14** tests passing; tagged `v0.1.4` and pushed to `main` for automated GitHub Pages deployment.

## 2026-12-17 — Single-Line Auto-Sized Sheet Columns & Descriptive Hyperlinks Convention

- **Spreadsheet Auto-Sizing (`scripts/generate_review_sheet_v2.py` `v0.2.1`):**
  - Disabled wrapping (`wrap_text=False` / `OVERFLOW_CELL`) and enabled per-tab column auto-sizing on Columns A (`Current Page`) and B (`Proposed New Location`) both in the `.xlsx` generator and in-place on the live Google Sheet (`LWS Website Redesign — Layer 1 Page Mapping`) via an atomic `gsheets mutate raw-batch` call.
- **Descriptive Hyperlinks Convention (`AGENTS.md`, Process Plan Doc, Email Draft):**
  - Added rule in `AGENTS.md` to use descriptive hyperlinked titles instead of raw URLs across documents, emails, and spreadsheets; updated `docs/drafts/email_jill_charlotte_lws_redesign_proposal.md` and synced `docs/lws_website_redesign_team_process_collaboration_plan.md` into the live Google Doc (`15BKe6A_NszJpp5qeIcFnGRNzKeB2z1-Qy3FXI6yYjf4`), logging decisions `D-11` and `D-12` in `docs/decision_and_change_log.md`.
- **Verification:** **14/14** unit and integration tests passing.

## 2026-12-17 — Plain-English Pre-Launch / Post-Launch & Steps 1–5 Naming (`v0.1.5`)

- **Website Preview Banner & Footer Update (`scripts/build_site.py`):**
  - Updated team-facing preview banners and footer notices from `LAYER 1 STRUCTURE PREVIEW` / `LAYER 1.5` to plain-English **`STEP 1 PREVIEW — 1-to-1 Content Relocation Only`** (and `STEP 2 PREVIEW — Page Structure & Right-Sizing` for Step 2), removing `Priority Decisions (P-01–P-10)` and `Phase/Layer` jargon.
- **Synced Roadmap Doc, Google Sheet & Email Draft:**
  - Rewrote `docs/lws_website_redesign_team_process_collaboration_plan.md` around **Pre-Launch (Steps 1–4)** and **Post-Launch (Step 5)** with **mobile-first design**, omitted Roles and Check-In Questions sections, removed all GitHub references, and synced into the live Google Doc (`LWS Website Redesign — Proposed Process & Roadmap`).
  - Renamed active Google Sheet cleanly to `LWS Website Redesign — Step 1 Page Mapping` and updated `Overview!A1` to `LWS Website Redesign — Step 1: 1-to-1 Page Mapping` (matching `scripts/generate_review_sheet_v2.py`).
  - Moved the 3 immediate alignment questions into `docs/drafts/email_jill_charlotte_lws_redesign_proposal.md` and logged decisions `D-13` and `D-14` in `docs/decision_and_change_log.md`.
- **Verification & Deployment:** **14/14** tests passing; tagged `v0.1.5` and pushed to `main` for automated Pages deployment.

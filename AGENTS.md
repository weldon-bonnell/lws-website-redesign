# AGENTS.md — LWS Website Redesign Project

**Project:** Learner Well-Being and Success (LWS) Website Redesign — Faculty of Medicine, Memorial University of Newfoundland  
**Primary Role of AI Assistant:** Technical Integrator, Information Architect, Prototype Builder, and Automated Deliverable Compiler.  
**Active Gate & Status:** **Phase 1 — Layer 1 (`v0.1`: Pure 1-to-1 Content Relocation)** is live for team review (Gate 1). Layer 1.5 (`v0.2`) right-sizing, redirect, and gap-audit tooling is built, verified, and ready to run once Layer 1 review closes.  
**Version Control (GitHub):** `https://github.com/weldon-bonnell/lws-website-redesign` (`main` branch, tagged `v0.1`; `/docs/` kept local-only via `.gitignore`).  
**Live Non-Live Draft Hosting (GitHub Pages):** `https://weldon-bonnell.github.io/lws-website-redesign/` (auto-tested and deployed from `/content/pages/` on push to `main` via `.github/workflows/deploy-pages.yml`; Review Summary at `/_audit/`).

---

## 1. Authoritative Specification Library (`/docs/` — Local-Only, Gitignored)

Always consult the specification documents in `/docs/` before making structural, visual, or workflow decisions. When conflicts arise, follow the **Master Specification (v1.6)** and **Team Process Plan (v1.3)** over older notes.

1. **`docs/lws_website_redesign_single_source_of_truth_master_specification.md`** — **Single Source of Truth:** T4 constraints, live FoM benchmark patterns (Admissions & Finance), mobile-first rules, "Click Over Long Scroll" principle, Audience Scope tagging, and merged 5-Theme / 19-Topic starting strawman.
2. **`docs/lws_website_redesign_team_process_collaboration_plan.md`** — **Two-Phase Gate-Driven Workflow:** Defines clear roles (Jill, Charlotte, Weldon, Collaboratively Assigned Theme Owners, Jacquelin) and execution gates—**Phase 1 MVP** (Layer 1 -> Layer 1.5 -> Layer 3 Pre-Populated Copy -> Automated `.docx` Handoff) followed by **Phase 2** (Layer 2 Visual & Banner Polish). Avoid hardcoding calendar dates.
3. **`docs/lws_website_redesign_layer_1_proposed_restructuring_map.md`** — **Merged Legacy-to-New Restructuring Strawman:** Maps all 10 legacy LWS sections (97 crawled internal pages + 6 external sidebar pointers + Homepage elements) into the merged MarComm + Charlotte strawman (including Level 3 *Physician Shadowing*, *Unmatched Student Resources*, *Well-Being Programs*, *LWS Resource Guide*, *List of Acronyms*, and *Travel Funding* under *Scholarships and Funding*), tracks `Audience Scope`, and lists the 10 Priority Decisions (`P-01`–`P-10`).
4. **`docs/lws_website_redesign_layer_2_visual_system_programmatic_banner_spec_per_page_layout_blueprint.md`** — **Phase 2 Visual & Banner Spec:** Memorial brand palette (`#862633` Claret, Cool/Warm Greys), Avenir/Arial typography, 2× PNG asset specs (`4:1`, `5:1`, `12:5`), and per-page component stacks.
5. **`docs/lws_website_t4_word_deliverable_blueprint_content_tracker.md`** — **Final Word (`.docx`) Deliverable Spec:** Heading-to-sidebar rules (4 levels max), Page Breaks, programmatic Courier `[FOR JACQUELIN: ...]` builder notes, single-source export architecture, and Launch Redirect Map.

---

## 2. Hard Technical & Design Constraints (Non-Negotiable)

* **FoM T4 Frame:** Keep the standard Faculty of Medicine top header/mega-menu frame (never invent custom top nav tabs). LWS navigation lives in the **LWS-exclusive left sidebar** (desktop/tablet) and is **100% duplicated inside main page content** (mobile-first, because the sidebar collapses into a hidden hamburger icon on phones).
* **Maximum 4 Hierarchy Levels:** `Level 1 (LWS Home) -> Level 2 (Theme) -> Level 3 (Topic) -> Level 4 (Focused Subpage)`. Never create Level 5 pages; flatten legacy 5-level folders (e.g., *Phase 1–4*, *Well-Being Initiatives*, nested NL/PEI/Resident splits) into Level 4 or into in-page headings/accordions.
* **Accreditation & Safety Rules:** Keep **Mistreatment** at **Level 3** under *Academics and Well-Being* (and prominently on Homepage). Never collapse urgent distress, crisis, or after-hours contacts inside an accordion.
* **No 3×2 Grids or Nested Accordions:** Use **2-column clickable banner grids** (2×2 = 4 tiles or wrapping 2-column rows) and **single-level `+` accordions** grouped under static headings.
* **Mobile-First "Click Over Long Scroll" & Above-the-Fold Imagery:**
  * Prefer discrete clickable choices or compact accordions over forcing 3–4 iPhone scrolls.
  * In Phase 2 visuals, keep navigation/content visible above the fold on phones: place navigation ahead of photos, or use compact fixed-ratio landscape banners (`4:1` hero, `5:1` section banner) scaling proportionally with window width.
* **Audience Scope Handling:** Never use manual colour-coded tables or 5th-level pages for audience splits. Store `audience_scope` metadata (`General` | `NL` | `PEI` | `Residents` | `Faculty and Staff` | `All / Multi-Campus`) in CSV/YAML and render cleanly via static subheadings or labelled single-level accordion bars.
* **URL-Safe Naming:** Avoid `&`, commas, and parentheses in page titles/slugs (use `and`, e.g., `academics-and-well-being`, `scholarships-and-funding`).
* **Anti-Hallucination & Sandbox Hygiene:** Never invent phone numbers, staff names, emails, hours, or policies—use legacy scraped content or explicit `[LWS TO CONFIRM: ...]` tags. Include `<meta name="robots" content="noindex, nofollow">` and a subtle `NON-LIVE DRAFT PREVIEW` top ribbon on every generated HTML page.

---

## 3. Single-Source Architecture & Phase/Layer Rules

* **Single Source of Truth in Code (`/content/` & `/data/`):**
  * Store every webpage's structure and content in structured YAML or JSON files under `/content/pages/` (rendered by `/scripts/build_site.py` into static HTML in `/dist/`, exported to pre-populated Theme docs for Layer 3, and compiled by `/scripts/export_docx.py` into `/exports/LWS_Website_Redesign_Deliverable.docx`).
  * Maintain `/data/site_map_tracker.csv` with `page_id`, `legacy_title`, `legacy_breadcrumb`, `old_live_url`, `new_draft_url`, `theme`, `topic`, `sidebar_level`, `audience_scope`, `charlotte_master_ref`, `layer1_status`, `priority_flag`, `layer1_5_decision`, and `redirect_target_url`.
* **Respect the Active Phase & Layer:**
  * **Phase 1 — Layer 1 (`v0.1`):** Perform a **strict 1-to-1 relocation** of existing legacy LWS pages into the merged 5-Theme / 19-Topic strawman. **Do NOT** merge, condense, rewrite, or delete pages yet (only flatten 5-level folders to Level 4 and deduplicate identical menu pointers). Keep styling clean and wireframe-plain so reviewers focus solely on placement and `Audience Scope`.
  * **Phase 1 — Layer 1.5 (`v0.2`):** Execute approved right-sizing decisions (`Keep as Level 3/4 Page` vs. `Fold into (+) Accordion` vs. `Retire / Redirect`) and run an internal gap audit against the MarComm checklist (never render raw MarComm questions verbatim as public headings).
  * **Phase 1 — Layer 3 MVP (`v0.3` -> `v1.0`):** Export **6 pre-populated per-Theme editing docs** (+ Homepage) already filled with scraped live text, integrate approved edits, run a "Say It Once" and link-validation audit, and compile Jacquelin's single `.docx` + Launch Redirect Map CSV.
  * **Phase 2 — Layer 2 Visual Polish (`v1.1` -> `v2.0`):** Generate programmatic MUN-branded 2× PNG banners from `/assets/banners.json`, enable full T4-mirroring visual components, test on iPhone viewports, and export `/exports/media/` + visual placement guide.

---

## 4. Working Conventions

* **Before Writing Code:** Always propose a clear plan first (file changes, scraper/builder logic, and verification steps) before generating or modifying files.
* **Keep Email Drafts & Long Documents Out of Chat:** Always save email drafts, memos, process overviews, and other long-form documents as Markdown files under `/docs/drafts/` (or `/docs/`, kept local-only via `.gitignore`) rather than pasting full drafts into chat messages. In chat, share only a concise summary and a clickable file link.
* **Maintain the Running Decision & Rationale Log:** Record every structural, UX, workflow, and design decision—along with its trigger/feedback, rationale, and critiques or tradeoffs to watch—in `/docs/decision_and_change_log.md` (local-only). Keep `dev_log.md` focused on technical releases and test verification.
* **Clean Drive Naming for Shared Sheets & Docs:** Keep the active team-facing Google Sheet/Doc cleanly named with no version or draft suffix (e.g., `LWS Website Redesign — Layer 1 Page Mapping`). When creating a new iteration, rename the superseded Drive file by appending a `YYYY-MM-DD HH:MM` timestamp so history is preserved without confusing collaborators.
* **Use Descriptive Hyperlinks Instead of Raw URLs:** Whenever possible in documents, emails, spreadsheets, and notes, use clean descriptive titles with embedded hyperlinks (e.g., `[LWS Draft Preview](https://...)` or `=HYPERLINK(...)` in spreadsheets) rather than exposing full raw URLs.
* **Atomic, Reversible Edits & GitHub Version Control:** All project code, offline snapshots (`/legacy_snapshot/`), structured content (`/content/pages/`), and tracker data (`/data/`) are version-controlled on GitHub (`https://github.com/weldon-bonnell/lws-website-redesign`). Keep commits modular and tag review gates cleanly (`v0.1`, `v0.2`, `v0.3`, `v1.0`, `v2.0`). Pushing to `main` automatically runs tests and redeploys the live `noindex` preview on GitHub Pages (`https://weldon-bonnell.github.io/lws-website-redesign/`). Keep internal planning documents under `/docs/` local-only (gitignored).
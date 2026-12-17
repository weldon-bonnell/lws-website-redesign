"""TDD unit and integration tests for Phase 1 — Layer 1.5 (v0.2) right-sizing (v0.2.0)."""

import csv
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from scripts.apply_layer1_5 import (
    apply_layer1_5_decisions,
    export_redirect_map_csv,
    write_retired_archive,
)
from scripts.audit_gaps import run_gap_audit, write_gap_report
from scripts.build_site import build_static_site
from scripts.common import LWS_ROOT_URL
from scripts.map_layer1 import load_content_files, map_snapshot_to_content, write_content_files


def _snap_page(rel_path: str, title: str, breadcrumb: str, body_html: str):
    url = LWS_ROOT_URL + rel_path.lstrip("/")
    return {
        "old_live_url": url,
        "final_url": url,
        "http_status": 200,
        "legacy_title": title,
        "legacy_breadcrumb": breadcrumb,
        "body_html": body_html,
        "body_markdown": title,
        "sidebar_occurrences": [breadcrumb],
        "outbound_links": [],
        "snapshot_file": f"pages/{rel_path.strip('/').replace('/', '__') or 'index'}.json",
    }


class TestLayer15RightSizing(unittest.TestCase):
    """Verify moves, label updates, accordion folding, safety guardrails, redirects, and gap audit."""

    def setUp(self):
        self.snapshot = {
            "root_url": LWS_ROOT_URL,
            "pages": [
                _snap_page(
                    "",
                    "Learner Well-Being and Success",
                    "Learner Well-Being and Success",
                    "<p>Welcome to LWS.</p>",
                ),
                _snap_page(
                    "new-learners/",
                    "New Learners",
                    "Learner Well-Being and Success > New Learners",
                    "<p>Check <a href='" + LWS_ROOT_URL + "new-learners/bls-course/'>BLS Course</a> "
                    "and <a href='" + LWS_ROOT_URL + "career-advising/phase-4/carms-preparation/carms-2024/'>CaRMS 2024</a>.</p>",
                ),
                _snap_page(
                    "new-learners/bls-course/",
                    "BLS Course",
                    "Learner Well-Being and Success > New Learners > BLS Course",
                    "<p>Complete BLS before orientation.</p><details><summary>Nested</summary><p>Flattened</p></details>",
                ),
                _snap_page(
                    "new-learners/registration/",
                    "Registration",
                    "Learner Well-Being and Success > New Learners > Registration",
                    "<p>Registration instructions for incoming MD learners.</p>",
                ),
                _snap_page(
                    "well-being/counselling-services/for-distressed-learners/",
                    "For Distressed Learners",
                    "Learner Well-Being and Success > Well-Being > Counselling Services > For Distressed Learners",
                    "<p>Call 988 or 811 immediately if in crisis.</p>",
                ),
                _snap_page(
                    "for-faculty--staff/",
                    "For Faculty & Staff",
                    "Learner Well-Being and Success > For Faculty & Staff",
                    "<p>How faculty and staff can refer learners.</p>",
                ),
                _snap_page(
                    "career-advising/phase-4/carms-preparation/carms-2024/",
                    "CaRMS 2024",
                    "Learner Well-Being and Success > Career Advising > Phase 4 > CaRMS Preparation > CaRMS 2024",
                    "<p>Outdated 2024 cycle details.</p>",
                ),
                _snap_page(
                    "financial-guidance/housing/",
                    "Housing",
                    "Learner Well-Being and Success > Financial Guidance > Housing",
                    "<p>Housing details for St. John's and PEI.</p>",
                ),
            ],
            "external_sidebar_pointers": [
                {
                    "title": "Professionalism & Mistreatment",
                    "menu_path": "Research & Policies > Professionalism & Mistreatment",
                    "url": "https://www.mun.ca/medicine/current-learners/professionalism-and-mistreatment/",
                }
            ],
        }
        self.l1_pages, self.l1_tracker = map_snapshot_to_content(self.snapshot)

    def test_moves_label_renames_accordions_safety_redirects_and_gaps(self):
        # Simulate team decisions in tracker rows
        decisions = [dict(r) for r in self.l1_tracker]
        for row in decisions:
            if row["new_draft_path"] == "/community/":
                # Rename Theme 1: Community -> Learner Life
                row["proposed_theme"] = "Learner Life"
                row["proposed_topic"] = "Learner Life"
            if row["new_draft_path"] == "/community/get-ready-for-med-school/bls-course/":
                row["layer1_5_decision"] = "Fold into (+) Accordion"
            if row["new_draft_path"] == "/community/get-ready-for-med-school/registration/":
                row["layer1_5_decision"] = "Keep as Level 3/4 Page"
            if row["new_draft_path"] == "/community/get-ready-for-med-school/housing/":
                # Approve moving Housing back to Finances and Funding -> Personal Finances
                row["layer1_review_decision"] = "Move Elsewhere"
                row["layer1_suggested_move"] = "Finances and Funding -> Personal Finances"
                row["layer1_5_decision"] = "Keep as Level 3/4 Page"
            if row["new_draft_path"] == "/academics-and-well-being/academic-supports/for-faculty-and-staff/":
                row["layer1_5_decision"] = "Fold into (+) Accordion"
            if row["new_draft_path"] == "/career-development/carms/carms-2024/":
                row["layer1_5_decision"] = "Retire / Redirect"
                row["redirect_target_url"] = "/career-development/carms/"
            if row["new_draft_path"] == "/academics-and-well-being/health-and-well-being/for-distressed-learners/":
                # Attempt to fold urgent page — must be hard-blocked by safety guardrail!
                row["layer1_5_decision"] = "Fold into (+) Accordion"

        result = apply_layer1_5_decisions(self.l1_pages, decisions)
        active = result["active_pages"]
        retired = result["retired_pages"]
        redirects = result["redirect_rows"]
        warnings = result["warnings"]
        by_path = {p["new_draft_path"]: p for p in active}

        # 1. Theme 1 renamed to Learner Life -> clean URL-safe slug cascade
        self.assertIn("/learner-life/", by_path)
        self.assertNotIn("/community/", by_path)
        self.assertIn("/learner-life/get-ready-for-med-school/", by_path)
        self.assertIn("/learner-life/get-ready-for-med-school/registration/", by_path)

        # 2. Approved move: Housing moved to /finances-and-funding/personal-finances/housing/
        self.assertIn("/finances-and-funding/personal-finances/housing/", by_path)
        self.assertNotIn("/learner-life/get-ready-for-med-school/housing/", by_path)

        # 3. Fold into (+) Accordion: BLS Course folded into parent & inner <details> flattened
        self.assertNotIn("/learner-life/get-ready-for-med-school/bls-course/", by_path)
        get_ready = by_path["/learner-life/get-ready-for-med-school/"]
        acc_groups = [b for b in get_ready["blocks"] if b["type"] == "accordion_group"]
        self.assertGreaterEqual(len(acc_groups), 1)
        bls_items = [it for g in acc_groups for it in g["items"] if it["id"] == "bls-course"]
        self.assertEqual(len(bls_items), 1)
        self.assertNotIn("<details", bls_items[0]["html"].lower())

        # Internal link rewriting: link to BLS Course now targets #acc-bls-course, CaRMS 2024 targets /career-development/carms/
        legacy_html = get_ready["blocks"][0]["html"]
        self.assertIn("#acc-bls-course", legacy_html)
        self.assertIn("/career-development/carms/", legacy_html)

        # Audience grouping for folded Faculty and Staff page
        acad = by_path["/academics-and-well-being/academic-supports/"]
        acad_groups = [b for b in acad["blocks"] if b["type"] == "accordion_group"]
        self.assertTrue(any("Faculty and Staff" in g["heading"] for g in acad_groups))

        # 4. Safety guardrail hard-blocked collapsing For Distressed Learners
        self.assertIn("/academics-and-well-being/health-and-well-being/for-distressed-learners/", by_path)
        self.assertTrue(any("For Distressed Learners" in w for w in warnings))

        # 5. Retire / Redirect: CaRMS 2024 removed from active, archived in retired, present in redirects
        self.assertNotIn("/career-development/carms/carms-2024/", by_path)
        self.assertTrue(any(p["title"] == "CaRMS 2024" for p in retired))
        carms_redir = [r for r in redirects if "carms-2024" in r["old_live_url"]]
        self.assertEqual(len(carms_redir), 1)
        self.assertEqual(carms_redir[0]["disposition"], "Retired / Redirected")
        self.assertEqual(carms_redir[0]["final_destination_path"], "/career-development/carms/")

        # External link alert preserved on Registration redirect row
        reg_redir = [r for r in redirects if "new-learners/registration/" in r["old_live_url"]]
        self.assertEqual(len(reg_redir), 1)
        self.assertIn("Admissions", reg_redir[0]["external_link_alert"])

        # 6. Gap Audit inserts [LWS TO CONFIRM: Missing content ...] without verbatim MarComm question headings
        gap_summary = run_gap_audit(active)
        self.assertGreater(gap_summary["missing_count"], 0)
        for page in active:
            for block in page.get("blocks", []):
                if block.get("type") == "gap_placeholder":
                    self.assertIn("[LWS TO CONFIRM: Missing content", block["placeholder_text"])
                    self.assertFalse(block["heading"].strip().endswith("?"))

        # 7. Full file outputs + HTML build verification
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            content_dir = tmp_path / "content" / "pages"
            retired_dir = tmp_path / "content" / "retired"
            dist_dir = tmp_path / "dist"
            redir_csv = tmp_path / "redirect_map.csv"
            gap_md = tmp_path / "gap_report.md"

            write_content_files(active, content_dir)
            # Simulate macOS iCloud conflict copy and verify load_content_files ignores it
            (content_dir / "index 2.json").write_text('{"page_id": "BAD"}', encoding="utf-8")
            reloaded = load_content_files(content_dir)
            self.assertEqual(len(reloaded), len(active))

            write_retired_archive(retired, retired_dir)
            self.assertTrue(any(retired_dir.glob("*.json")))

            export_redirect_map_csv(redirects, redir_csv, base_url="http://localhost:8000")
            with redir_csv.open("r", encoding="utf-8") as fh:
                csv_rows = list(csv.DictReader(fh))
                self.assertEqual(len(csv_rows), len(redirects))

            write_gap_report(gap_summary, gap_md)
            self.assertIn("MarComm Coverage Gap Audit", gap_md.read_text(encoding="utf-8"))

            build_static_site(
                active,
                result["updated_tracker_rows"],
                dist_dir,
                stage="layer1.5",
                redirect_rows=redirects,
                gap_summary=gap_summary,
            )

            # Verify zero nested <details>, valid internal links & #acc-* fragments, noindex, Layer 1.5 banner
            for html_file in sorted(dist_dir.rglob("*.html")):
                soup = BeautifulSoup(html_file.read_text(encoding="utf-8"), "html.parser")
                meta = soup.find("meta", attrs={"name": "robots"})
                self.assertEqual(meta.get("content"), "noindex, nofollow")
                banner = soup.select_one(".preview-banner")
                self.assertIn("LAYER 1.5 RIGHT-SIZING PREVIEW", banner.get_text(" ", strip=True))
                # Zero nested <details>
                for det in soup.find_all("details"):
                    self.assertIsNone(
                        det.find("details"),
                        f"Nested <details> violation in {html_file.relative_to(dist_dir)}",
                    )
                # All relative links resolve cleanly
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if href.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                        continue
                    path_part = href.split("#", 1)[0]
                    target = (html_file.parent / path_part).resolve()
                    if target.is_dir():
                        target = target / "index.html"
                    self.assertTrue(
                        target.exists(),
                        f"Broken relative link {href!r} on {html_file.relative_to(dist_dir)}",
                    )

            # Verify accordion renders cleanly on Get Ready page
            gr_html = dist_dir / "learner-life/get-ready-for-med-school/index.html"
            gr_soup = BeautifulSoup(gr_html.read_text(encoding="utf-8"), "html.parser")
            self.assertIsNotNone(gr_soup.find("details", id="acc-bls-course"))
            self.assertIsNotNone(gr_soup.select_one(".gap-placeholder"))


if __name__ == "__main__":
    unittest.main()

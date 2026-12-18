"""Integration tests for tracker CSV/XLSX export and static HTML site build (v0.1.0)."""

import csv
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
import openpyxl

from scripts.build_site import build_static_site
from scripts.common import LWS_ROOT_URL
from scripts.generate_tracker import export_tracker_csv, export_tracker_xlsx
from scripts.map_layer1 import map_snapshot_to_content


class TestTrackerAndBuild(unittest.TestCase):
    """Verify CSV/XLSX tracker output and wireframe-plain mobile-first HTML build."""

    def setUp(self):
        self.snapshot = {
            "root_url": LWS_ROOT_URL,
            "pages": [
                {
                    "old_live_url": LWS_ROOT_URL,
                    "final_url": LWS_ROOT_URL,
                    "http_status": 200,
                    "legacy_title": "Learner Well-Being and Success",
                    "legacy_breadcrumb": "Learner Well-Being and Success",
                    "body_html": "<p>Welcome message.</p>",
                    "body_markdown": "Welcome message.",
                    "sidebar_occurrences": ["Learner Well-Being and Success"],
                    "outbound_links": [],
                    "snapshot_file": "pages/index.json",
                },
                {
                    "old_live_url": LWS_ROOT_URL + "financial-guidance/housing/",
                    "final_url": LWS_ROOT_URL + "financial-guidance/housing/",
                    "http_status": 200,
                    "legacy_title": "Housing",
                    "legacy_breadcrumb": "Learner Well-Being and Success > Financial Guidance > Housing",
                    "body_html": "<p>Housing details for St. John's and PEI.</p>",
                    "body_markdown": "Housing details.",
                    "sidebar_occurrences": ["Financial Guidance > Housing"],
                    "outbound_links": [],
                    "snapshot_file": "pages/financial-guidance__housing.json",
                },
                {
                    "old_live_url": LWS_ROOT_URL + "career-advising/physician-shadowing/",
                    "final_url": LWS_ROOT_URL + "career-advising/physician-shadowing/",
                    "http_status": 200,
                    "legacy_title": "Physician Shadowing",
                    "legacy_breadcrumb": "Learner Well-Being and Success > Career Advising > Physician Shadowing",
                    "body_html": "<p>Shadowing guide.</p>",
                    "body_markdown": "Shadowing guide.",
                    "sidebar_occurrences": [
                        "Career Advising > Physician Shadowing",
                        "Career Advising > Phase 1 > Physician Shadowing",
                    ],
                    "outbound_links": [],
                    "snapshot_file": "pages/career-advising__physician-shadowing.json",
                },
            ],
            "external_sidebar_pointers": [],
        }
        self.pages, self.tracker_rows = map_snapshot_to_content(self.snapshot)

    def test_csv_and_xlsx_export_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "site_map_tracker.csv"
            xlsx_path = tmp_path / "LWS_Layer1_Restructuring_Review.xlsx"

            export_tracker_csv(self.tracker_rows, csv_path, base_url="http://localhost:8000")
            export_tracker_xlsx(self.tracker_rows, self.pages, xlsx_path, base_url="http://localhost:8000")

            # Verify CSV columns
            with csv_path.open("r", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                headers = reader.fieldnames or []
                for col in [
                    "page_id",
                    "legacy_title",
                    "legacy_breadcrumb",
                    "old_live_url",
                    "new_draft_url",
                    "proposed_theme",
                    "proposed_topic",
                    "sidebar_level",
                    "audience_scope",
                    "charlotte_master_ref",
                    "layer1_status",
                    "priority_flag",
                    "layer1_review_decision",
                    "layer1_5_decision",
                ]:
                    self.assertIn(col, headers)
                rows = list(reader)
                self.assertGreaterEqual(len(rows), 25)
                housing_rows = [r for r in rows if r["legacy_title"] == "Housing"]
                self.assertEqual(len(housing_rows), 1)
                self.assertEqual(
                    housing_rows[0]["new_draft_url"],
                    "http://localhost:8000/community/get-ready-for-med-school/housing/",
                )

            # Verify 3-tab XLSX workbook & data validations
            wb = openpyxl.load_workbook(xlsx_path)
            self.assertEqual(len(wb.sheetnames), 3)
            self.assertEqual(wb.sheetnames[0], "START HERE - Priority Decisions")
            self.assertEqual(wb.sheetnames[1], "Full Legacy Tracker (Old-New)")
            self.assertEqual(wb.sheetnames[2], "Theme Roll-Up & Gap Check")

            tab2 = wb[wb.sheetnames[1]]
            self.assertGreaterEqual(len(tab2.data_validations.dataValidation), 3)

    def test_static_html_build_meets_layer1_and_mobile_guardrails(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist_dir = Path(tmp) / "dist"
            build_static_site(self.pages, self.tracker_rows, dist_dir)

            # Verify robots.txt blocks indexing
            robots = (dist_dir / "robots.txt").read_text(encoding="utf-8")
            self.assertIn("Disallow: /", robots)

            # Inspect every generated HTML page
            html_files = sorted(dist_dir.rglob("*.html"))
            self.assertGreaterEqual(len(html_files), 25)

            for html_file in html_files:
                soup = BeautifulSoup(html_file.read_text(encoding="utf-8"), "html.parser")
                # Mandatory noindex meta tag
                meta = soup.find("meta", attrs={"name": "robots"})
                self.assertIsNotNone(meta, f"Missing robots meta on {html_file}")
                self.assertEqual(meta.get("content"), "noindex, nofollow")

                # Mandatory Step 1 preview top banner
                banner = soup.select_one(".preview-banner")
                self.assertIsNotNone(banner, f"Missing preview banner on {html_file}")
                self.assertIn("STEP 1 PREVIEW — 1-to-1 Content Relocation Only", banner.get_text(" ", strip=True))

                # Verify all relative internal links resolve to an existing file in dist_dir
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if href.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                        continue
                    target = (html_file.parent / href).resolve()
                    if target.is_dir():
                        target = target / "index.html"
                    self.assertTrue(
                        target.exists(),
                        f"Broken internal link {href!r} on {html_file.relative_to(dist_dir)}",
                    )

            # Check collapsible relocated page metadata bar on Housing (no priority or audience pills)
            housing_html = dist_dir / "community/get-ready-for-med-school/housing/index.html"
            self.assertTrue(housing_html.exists())
            hsoup = BeautifulSoup(housing_html.read_text(encoding="utf-8"), "html.parser")
            meta_bar = hsoup.select_one("details.l1-meta-bar")
            self.assertIsNotNone(meta_bar, "Metadata box should be a collapsible <details class='l1-meta-bar'>")
            self.assertFalse(meta_bar.has_attr("open"), "Metadata box should be collapsed by default")
            summary = meta_bar.find("summary")
            self.assertIsNotNone(summary)
            self.assertIsNone(meta_bar.select_one(".meta-pill-scope"), "Audience scope pill must be omitted")
            self.assertIsNone(meta_bar.select_one(".meta-pill-prio"), "Priority pill must be omitted")
            self.assertNotIn("Priority", summary.get_text(" ", strip=True))
            meta_text = meta_bar.get_text(" ", strip=True)
            self.assertIn("Financial Guidance > Housing", meta_text)
            self.assertIsNotNone(meta_bar.find("a", href=LWS_ROOT_URL + "financial-guidance/housing/"))

            # Verify replicated Memorial University Faculty of Medicine Stratum chrome
            outer = hsoup.find(id="outer-container")
            self.assertIsNotNone(outer, "Missing MUN #outer-container wrapper")
            outer_classes = set(outer.get("class") or [])
            for required_cls in ("Blue-2727", "production-medicine-facultyof", "number-of-menu-items-7"):
                self.assertIn(required_cls, outer_classes)

            # Official MUN Stratum stylesheets linked
            css_hrefs = [link.get("href", "") for link in hsoup.find_all("link", rel="stylesheet")]
            self.assertTrue(any("mun.ca/appinclude/stratum/css/app.css" in h for h in css_hrefs))
            self.assertTrue(any("mun.ca/appinclude/stratum/css/bottom.css" in h for h in css_hrefs))
            self.assertTrue(any("medicine/facultyof/resources/css/site.css" in h for h in css_hrefs))

            # Masthead, Faculty of Medicine banner, 7-tab top nav (none highlighted, matching top-level FoM unit like Admissions)
            self.assertIsNotNone(hsoup.find(id="masthead"))
            site_title = hsoup.find(id="site-title-desktop")
            self.assertIsNotNone(site_title)
            self.assertIn("Faculty of Medicine", site_title.get_text(" ", strip=True))
            top_items = hsoup.select("#top-menu > ul > li")
            self.assertEqual(len(top_items), 7)
            self.assertIsNone(
                hsoup.select_one("#top-menu .currentbranch0, #top-menu li.active"),
                "Top-level FoM unit (like Admissions) must not highlight Administrative Departments",
            )
            for a in hsoup.select("#top-menu a[href], #masthead a[href], footer#footer a[href]"):
                self.assertTrue(
                    a["href"].startswith(("https://", "http://", "mailto:", "#")),
                    f"MUN global chrome link must be absolute, got {a['href']!r}",
                )

            # MUN breadcrumbs start directly at FoM Home -> Learner Well-Being and Success (no Administrative Departments)
            bc_items = [li.get_text(" ", strip=True) for li in hsoup.select("ul.breadcrumb > li")]
            self.assertNotIn("Administrative Departments", bc_items)
            self.assertEqual(bc_items[1], "Learner Well-Being and Success")
            self.assertEqual(bc_items[-1], "Housing")

            # MUN left sidebar starts directly with the 5 LWS Themes (no LWS office name wrapper at top level)
            top_sidebar_links = [
                a.get_text(" ", strip=True)
                for a in hsoup.select("#left-menu > ul > li > a, #left-menu > ul > li > span > a")
            ]
            self.assertEqual(
                top_sidebar_links,
                [
                    "Community",
                    "Academics and Well-Being",
                    "Career Development",
                    "Finances and Funding",
                    "About",
                ],
            )
            self.assertNotIn("Learner Well-Being and Success", top_sidebar_links)
            # Active branch on Housing expands Community -> Get Ready for Med School -> Housing
            self.assertIsNotNone(hsoup.select_one("#left-menu span.currentbranch0"))
            self.assertIsNotNone(hsoup.select_one("#left-menu a[aria-current='page']"))
            self.assertIsNotNone(hsoup.find(id="sub-menu"))
            self.assertIsNotNone(hsoup.find("footer", id="footer"))

            # On LWS Home, left sidebar shows only the 5 top-level Themes (matching MUN Admissions home)
            home_soup = BeautifulSoup((dist_dir / "index.html").read_text(encoding="utf-8"), "html.parser")
            self.assertEqual(len(home_soup.select("#left-menu ul ul")), 0)
            home_bc = [li.get_text(" ", strip=True) for li in home_soup.select("ul.breadcrumb > li")]
            self.assertEqual(home_bc[-1], "Learner Well-Being and Success")
            self.assertNotIn("Administrative Departments", home_bc)

            # Verify redundant in-page child-nav box is omitted in Layer 1 preview (relying on MUN sidebar)
            get_ready_html = dist_dir / "community/get-ready-for-med-school/index.html"
            gsoup = BeautifulSoup(get_ready_html.read_text(encoding="utf-8"), "html.parser")
            self.assertIsNone(gsoup.select_one(".child-nav-section"))
            sidebar_links = [a.get_text(" ", strip=True) for a in gsoup.select("#left-menu a")]
            self.assertIn("Housing", sidebar_links)


if __name__ == "__main__":
    unittest.main()

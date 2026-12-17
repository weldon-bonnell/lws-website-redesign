"""TDD tests for streamlined 6-column per-legacy-section Layer 1 review workbook (v0.2.0)."""

import tempfile
import unittest
from pathlib import Path

import openpyxl

from scripts.common import LWS_ROOT_URL
from scripts.generate_review_sheet_v2 import CHEVRON, export_streamlined_review_xlsx
from scripts.map_layer1 import map_snapshot_to_content


class TestStreamlinedReviewSheetV2(unittest.TestCase):
    """Verify per-legacy-section tabs, 6-column chevron paths, and short clickable links."""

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
                    "body_html": "<p>Welcome.</p>",
                    "body_markdown": "Welcome.",
                    "sidebar_occurrences": ["Learner Well-Being and Success"],
                    "outbound_links": [],
                    "snapshot_file": "pages/index.json",
                },
                {
                    "old_live_url": LWS_ROOT_URL + "career-advising/",
                    "final_url": LWS_ROOT_URL + "career-advising/",
                    "http_status": 200,
                    "legacy_title": "Career Advising",
                    "legacy_breadcrumb": "Learner Well-Being and Success > Career Advising",
                    "body_html": "<p>Career advising overview.</p>",
                    "body_markdown": "Career advising overview.",
                    "sidebar_occurrences": ["Career Advising"],
                    "outbound_links": [],
                    "snapshot_file": "pages/career-advising.json",
                },
                {
                    "old_live_url": LWS_ROOT_URL + "career-advising/phase-3/carms-documents/personal-letter/",
                    "final_url": LWS_ROOT_URL + "career-advising/phase-3/carms-documents/personal-letter/",
                    "http_status": 200,
                    "legacy_title": "Personal Letter",
                    "legacy_breadcrumb": "Learner Well-Being and Success > Career Advising > Phase 3 > CaRMS Documents > Personal Letter",
                    "body_html": "<p>Personal letter tips.</p>",
                    "body_markdown": "Personal letter tips.",
                    "sidebar_occurrences": ["Career Advising > Phase 3 > CaRMS Documents > Personal Letter"],
                    "outbound_links": [],
                    "snapshot_file": "pages/career-advising__phase-3__carms-documents__personal-letter.json",
                },
                {
                    "old_live_url": LWS_ROOT_URL + "financial-guidance/housing/",
                    "final_url": LWS_ROOT_URL + "financial-guidance/housing/",
                    "http_status": 200,
                    "legacy_title": "Housing",
                    "legacy_breadcrumb": "Learner Well-Being and Success > Financial Guidance > Housing",
                    "body_html": "<p>Housing info.</p>",
                    "body_markdown": "Housing info.",
                    "sidebar_occurrences": ["Financial Guidance > Housing"],
                    "outbound_links": [],
                    "snapshot_file": "pages/financial-guidance__housing.json",
                },
            ],
            "external_sidebar_pointers": [],
        }
        self.pages, self.tracker_rows = map_snapshot_to_content(self.snapshot)

    def test_v2_workbook_6col_chevron_paths_and_clean_overview(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "LWS_Layer1_Page_Mapping.xlsx"
            export_streamlined_review_xlsx(
                self.tracker_rows,
                out_path,
                base_url="https://weldon-bonnell.github.io/lws-website-redesign",
            )
            wb = openpyxl.load_workbook(out_path)

            # Overview tab first, clean title (no "v2 Draft"), no Priority or Gap Check tabs
            self.assertEqual(wb.sheetnames[0], "Overview")
            self.assertNotIn("v2", str(wb["Overview"]["A1"].value).lower())
            self.assertNotIn("draft", str(wb["Overview"]["A1"].value).lower())
            self.assertIn("Career Advising", wb.sheetnames)
            self.assertIn("Financial Guidance", wb.sheetnames)
            self.assertIn("Homepage & Other", wb.sheetnames)
            self.assertFalse(any("Priority" in s for s in wb.sheetnames))
            self.assertFalse(any("Gap Check" in s for s in wb.sheetnames))

            # Inspect Career Advising tab: exactly 6 columns, chevron-separated clickable HYPERLINK paths
            ca_ws = wb["Career Advising"]
            headers = [ca_ws.cell(1, c).value for c in range(1, 7)]
            self.assertEqual(
                headers,
                [
                    "Current Page (Click for Live MUN)",
                    "Proposed New Location (Click to Preview)",
                    "Decision",
                    "Suggested New Location",
                    "Reviewer Notes",
                    "Page ID",
                ],
            )
            self.assertIsNone(ca_ws.cell(1, 7).value)

            # Row 2 should be the landing page first
            self.assertIn("Career Advising (Landing Page)", str(ca_ws.cell(2, 1).value))
            self.assertIn('"Career Development"', str(ca_ws.cell(2, 2).value))

            # Personal Letter row omits redundant "Career Advising" prefix and preserves Phase 3 › CaRMS Documents › Personal Letter
            pl_row = None
            for r in range(2, ca_ws.max_row + 1):
                if "Personal Letter" in str(ca_ws.cell(r, 1).value or ""):
                    pl_row = r
                    break
            self.assertIsNotNone(pl_row)
            expected_cur = f"Phase 3{CHEVRON}CaRMS Documents{CHEVRON}Personal Letter"
            expected_new = f"Career Development{CHEVRON}CaRMS{CHEVRON}Personal Letter"
            self.assertIn(f'"{expected_cur}"', str(ca_ws.cell(pl_row, 1).value))
            self.assertIn(f'"{expected_new}"', str(ca_ws.cell(pl_row, 2).value))
            # Columns A & B must disable wrap_text and auto-size wide enough to fit full paths
            self.assertFalse(ca_ws.cell(pl_row, 1).alignment.wrap_text)
            self.assertFalse(ca_ws.cell(pl_row, 2).alignment.wrap_text)
            self.assertGreaterEqual(ca_ws.column_dimensions["A"].width, len(expected_cur))
            self.assertGreaterEqual(ca_ws.column_dimensions["B"].width, len(expected_new))
            self.assertGreaterEqual(len(ca_ws.data_validations.dataValidation), 1)


if __name__ == "__main__":
    unittest.main()

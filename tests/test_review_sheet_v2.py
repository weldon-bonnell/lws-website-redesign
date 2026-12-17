"""TDD tests for streamlined per-legacy-section Layer 1 review workbook (v2, v0.1.0)."""

import tempfile
import unittest
from pathlib import Path

import openpyxl

from scripts.common import LWS_ROOT_URL
from scripts.generate_review_sheet_v2 import export_streamlined_review_xlsx
from scripts.map_layer1 import map_snapshot_to_content


class TestStreamlinedReviewSheetV2(unittest.TestCase):
    """Verify per-legacy-section tabs, sort-safe hierarchy columns, and short clickable links."""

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

    def test_v2_workbook_structure_links_and_hierarchy(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "LWS_Layer1_Review_v2.xlsx"
            export_streamlined_review_xlsx(
                self.tracker_rows,
                out_path,
                base_url="https://weldon-bonnell.github.io/lws-website-redesign",
            )
            wb = openpyxl.load_workbook(out_path)

            # Overview tab first, followed by per-legacy-section tabs; no Priority or Gap Check tabs
            self.assertEqual(wb.sheetnames[0], "Overview")
            self.assertIn("Career Advising", wb.sheetnames)
            self.assertIn("Financial Guidance", wb.sheetnames)
            self.assertIn("Homepage & Other", wb.sheetnames)
            self.assertFalse(any("Priority" in s for s in wb.sheetnames))
            self.assertFalse(any("Gap Check" in s for s in wb.sheetnames))

            # Inspect Career Advising tab hierarchy & short clickable HYPERLINK formulas
            ca_ws = wb["Career Advising"]
            headers = [ca_ws.cell(1, c).value for c in range(1, 11)]
            self.assertEqual(headers[0], "Current Section")
            self.assertEqual(headers[1], "Current Folder / Sub-Section")
            self.assertEqual(headers[2], "Current Page (Click for Live MUN)")
            self.assertEqual(headers[3], "Proposed Theme")
            self.assertEqual(headers[4], "Proposed Topic")
            self.assertEqual(headers[5], "Proposed Draft Page (Click to Preview)")
            self.assertEqual(headers[6], "Decision")

            # Verify Personal Letter row preserves Phase 3 > CaRMS Documents hierarchy & uses HYPERLINK()
            pl_row = None
            for r in range(2, ca_ws.max_row + 1):
                val = str(ca_ws.cell(r, 3).value or "")
                if "Personal Letter" in val:
                    pl_row = r
                    break
            self.assertIsNotNone(pl_row)
            self.assertEqual(ca_ws.cell(pl_row, 1).value, "Career Advising")
            self.assertEqual(ca_ws.cell(pl_row, 2).value, "Phase 3 > CaRMS Documents")
            self.assertTrue(str(ca_ws.cell(pl_row, 3).value).startswith("=HYPERLINK("))
            self.assertIn('"Personal Letter"', str(ca_ws.cell(pl_row, 3).value))
            self.assertTrue(str(ca_ws.cell(pl_row, 6).value).startswith("=HYPERLINK("))
            self.assertGreaterEqual(len(ca_ws.data_validations.dataValidation), 1)


if __name__ == "__main__":
    unittest.main()

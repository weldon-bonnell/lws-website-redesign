"""Unit tests for Phase 1 Layer 1 1-to-1 relocation mapper (v0.1.0)."""

import unittest

from scripts.common import AUDIENCE_SCOPES, LWS_ROOT_URL, normalize_audience_scope
from scripts.map_layer1 import map_snapshot_to_content


def _make_page(rel_path: str, title: str, breadcrumb: str, body_html: str, sidebar_paths=None):
    url = LWS_ROOT_URL + rel_path.lstrip("/")
    return {
        "old_live_url": url,
        "final_url": url,
        "http_status": 200,
        "legacy_title": title,
        "legacy_breadcrumb": breadcrumb,
        "body_html": body_html,
        "body_markdown": title,
        "sidebar_occurrences": sidebar_paths or [breadcrumb],
        "outbound_links": [],
        "snapshot_file": f"pages/{rel_path.strip('/').replace('/', '__') or 'index'}.json",
    }


class TestLayer1Mapping(unittest.TestCase):
    """Verify 1-to-1 relocation, 4-level cap, deduplication, and triage fallback."""

    def setUp(self):
        self.snapshot = {
            "root_url": LWS_ROOT_URL,
            "pages": [
                _make_page(
                    "",
                    "Learner Well-Being and Success",
                    "Learner Well-Being and Success",
                    "<p>Welcome to LWS. <a href='https://www.mun.ca/medicine/media/lws/Guide.pdf'>LWS Resource Guide</a></p>",
                ),
                _make_page(
                    "well-being/well-being-initiatives/mug-up-podcast/",
                    "Mug Up Podcast",
                    "Learner Well-Being and Success > Well-Being > Well-Being Initiatives > Mug Up Podcast",
                    "<p>Intact Mug Up Podcast copy.</p>",
                ),
                _make_page(
                    "career-advising/phase-1/cim-assessments/",
                    "CiM Assessments",
                    "Learner Well-Being and Success > Career Advising > Phase 1 > CiM Assessments",
                    "<p>Intact CiM copy linking to <a href='"
                    + LWS_ROOT_URL
                    + "career-advising/physician-shadowing/'>Shadowing</a> and "
                    "<a href='mailto:lws@mun.ca'>email</a>.</p>",
                ),
                _make_page(
                    "career-advising/physician-shadowing/",
                    "Physician Shadowing",
                    "Learner Well-Being and Success > Career Advising > Physician Shadowing",
                    "<p>Canonical shadowing overview.</p>",
                    sidebar_paths=[
                        "Career Advising > Physician Shadowing",
                        "Career Advising > Phase 1 > Physician Shadowing",
                        "Career Advising > Phase 2 > Physician Shadowing",
                        "Career Advising > Phase 3 > Physician Shadowing",
                    ],
                ),
                _make_page(
                    "career-advising/unmatched-student-resources/second-iteration/",
                    "Second Iteration",
                    "Learner Well-Being and Success > Career Advising > Unmatched Student Resources > Second Iteration",
                    "<p>Unmatched 2nd iteration info.</p>",
                ),
                _make_page(
                    "financial-guidance/learner-travel-guidelines/",
                    "Learner Travel Guidelines",
                    "Learner Well-Being and Success > Financial Guidance > Learner Travel Guidelines",
                    "<p>Travel funding rules.</p>",
                ),
                _make_page(
                    "financial-guidance/housing/",
                    "Housing",
                    "Learner Well-Being and Success > Financial Guidance > Housing",
                    "<p>Housing info for St. John's and PEI.</p>",
                ),
                _make_page(
                    "research--policies/professionalism-and-mistreatment/",
                    "Professionalism & Mistreatment",
                    "Learner Well-Being and Success > Research & Policies > Professionalism & Mistreatment",
                    "<p>Mistreatment reporting pathway.</p>",
                ),
                _make_page(
                    "well-being/brand-new-undocumented-subpage/",
                    "Unexpected New Page",
                    "Learner Well-Being and Success > Well-Being > Unexpected New Page",
                    "<p>Must not be silently dropped.</p>",
                ),
            ],
            "external_sidebar_pointers": [
                {
                    "title": "Mentorship",
                    "menu_path": "Mentorship",
                    "url": "https://www.mun.ca/medicine/faculty-and-staff-resources/mentorship/",
                }
            ],
        }

    def test_audience_scope_normalization(self):
        self.assertEqual(normalize_audience_scope("NL / PEI (UGME)")[0], "All / Multi-Campus")
        self.assertEqual(normalize_audience_scope("PEI")[0], "PEI")
        self.assertEqual(normalize_audience_scope("Faculty and Staff")[0], "Faculty and Staff")
        for val in AUDIENCE_SCOPES:
            self.assertEqual(normalize_audience_scope(val)[0], val)

    def test_core_5_themes_and_19_topics_present_and_max_depth_4(self):
        pages, tracker_rows = map_snapshot_to_content(self.snapshot)
        by_path = {p["new_draft_path"]: p for p in pages}

        # Verify max sidebar depth <= 4 across all generated pages
        for page in pages:
            self.assertLessEqual(
                page["sidebar_level"],
                4,
                f"Exceeded T4 4-level limit on {page['new_draft_path']}",
            )
            self.assertNotIn("&", page["new_draft_path"])
            self.assertNotIn("(", page["new_draft_path"])
            self.assertNotIn(",", page["new_draft_path"])

        # Verify 5 Themes at Level 2
        themes = [p for p in pages if p["sidebar_level"] == 2]
        self.assertEqual(len(themes), 5)

        # Verify 19 merged Topics at Level 3
        topics = [p for p in pages if p["sidebar_level"] == 3]
        self.assertEqual(len(topics), 19)

        # Key merged strawman Level 3 promotions
        for required_l3 in [
            "/academics-and-well-being/mistreatment/",
            "/career-development/physician-shadowing/",
            "/career-development/unmatched-student-resources/",
            "/community/well-being-programs/",
            "/about/lws-resource-guide/",
            "/about/list-of-acronyms/",
            "/finances-and-funding/scholarships-and-funding/",
        ]:
            self.assertIn(required_l3, by_path)
            self.assertEqual(by_path[required_l3]["sidebar_level"], 3)

        # Verify 5-level legacy pages flattened to Level 4 with intact text & legacy breadcrumb
        mug_up = by_path["/community/well-being-programs/mug-up-podcast/"]
        self.assertEqual(mug_up["sidebar_level"], 4)
        self.assertIn("Intact Mug Up Podcast copy.", mug_up["blocks"][0]["html"])
        self.assertIn("Well-Being Initiatives > Mug Up Podcast", mug_up["legacy"]["legacy_breadcrumb"])

        # Travel Funding moved under Scholarships and Funding
        travel = by_path["/finances-and-funding/scholarships-and-funding/learner-travel-guidelines/"]
        self.assertEqual(travel["sidebar_level"], 4)
        self.assertEqual(travel["proposed_topic"], "Scholarships and Funding")

        # Housing moved under Community -> Get Ready for Med School with P-05
        housing = by_path["/community/get-ready-for-med-school/housing/"]
        self.assertEqual(housing["metadata"]["priority_flag"], "P-05")

        # Internal LWS link rewritten to new draft path while mailto stays intact
        cim = by_path["/career-development/professional-development/cim-assessments/"]
        self.assertIn('href="/career-development/physician-shadowing/"', cim["blocks"][0]["html"])
        self.assertIn('href="mailto:lws@mun.ca"', cim["blocks"][0]["html"])

        # Duplicate menu pointers deduplicated in pages & recorded in tracker_rows
        dup_rows = [r for r in tracker_rows if r["layer1_status"] == "Duplicate Menu Link"]
        self.assertEqual(len(dup_rows), 3)
        for row in dup_rows:
            self.assertEqual(row["new_draft_path"], "/career-development/physician-shadowing/")

        # Auto-discovered legacy page never silently dropped
        triage = by_path["/academics-and-well-being/health-and-well-being/brand-new-undocumented-subpage/"]
        self.assertEqual(triage["sidebar_level"], 4)
        self.assertEqual(triage["metadata"]["layer1_status"], "Needs Triage (Auto-Discovered)")

        # External sidebar pointer (Mentorship) preserved without crawling outside LWS
        mentorship = by_path["/career-development/professional-development/mentorship/"]
        self.assertEqual(mentorship["metadata"]["priority_flag"], "P-06")
        self.assertIn("faculty-and-staff-resources/mentorship/", mentorship["legacy"]["old_live_url"])


if __name__ == "__main__":
    unittest.main()

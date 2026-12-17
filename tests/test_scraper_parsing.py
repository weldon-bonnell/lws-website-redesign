"""Unit tests for MUN T4 legacy scraping and HTML parsing (v0.1.0)."""

import unittest

from scripts.common import (
    LWS_ROOT_URL,
    is_crawlable_html_url,
    is_in_lws_subtree,
    normalize_url,
    sanitize_slug,
)
from scripts.scrape_legacy import (
    extract_lws_sidebar_entries,
    extract_page_data,
    html_to_markdown,
)

SAMPLE_T4_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <title>Physician Shadowing | Faculty of Medicine | Memorial University</title>
</head>
<body>
  <header>
    <h1>Faculty of Medicine</h1>
    <nav id="masthead-nav"><a href="/medicine/">Home</a></nav>
  </header>
  <div class="row breadcrumb-row">
    <ul class="breadcrumb">
      <li><a href="/medicine/">Home</a></li>
      <li><a href="/medicine/administrative-departments/">Administrative Departments</a></li>
      <li><a href="/medicine/administrative-departments/learner-well-being-and-success/">Learner Well-Being and Success</a></li>
      <li><a href="/medicine/administrative-departments/learner-well-being-and-success/career-advising/">Career Advising</a></li>
      <li>Physician Shadowing</li>
    </ul>
  </div>
  <div id="left-menu">
    <ul>
      <li><a href="https://www.mun.ca/medicine/admissions/">Admissions</a></li>
      <li>
        <span class="currentbranch0">
          <a href="/medicine/administrative-departments/learner-well-being-and-success/">Learner Well-Being and Success</a>
        </span>
        <ul class="multilevel-linkul-0">
          <li><a href="/medicine/administrative-departments/learner-well-being-and-success/career-advising/">Career Advising</a>
            <ul>
              <li><a href="/medicine/administrative-departments/learner-well-being-and-success/career-advising/phase-1/">Phase 1</a>
                <ul>
                  <li><a href="/medicine/administrative-departments/learner-well-being-and-success/career-advising/physician-shadowing/">Physician Shadowing</a></li>
                </ul>
              </li>
              <li><a href="/medicine/administrative-departments/learner-well-being-and-success/career-advising/physician-shadowing/">Physician Shadowing</a></li>
            </ul>
          </li>
          <li><a href="/medicine/faculty-and-staff-resources/mentorship/">Mentorship</a></li>
        </ul>
      </li>
    </ul>
  </div>
  <div id="content-body">
    <h1 class="page-title">Physician Shadowing</h1>
    <main>
      <div id="sb-content-inside">
        <div class="memorial-basic-content">
          <h2>Overview</h2>
          <p>Shadowing helps learners explore specialties. Contact <a href="mailto:lws@mun.ca">lws@mun.ca</a> or call <a href="tel:7098646373">709-864-6373</a>.</p>
          <ul>
            <li><a href="/medicine/media/production/medicine/documents/lws/Shadowing-Form.pdf">Download Form (PDF)</a></li>
            <li><a href="learner-faqs/">Learner FAQs</a></li>
            <li><a href="https://www.carms.ca/">CaRMS External</a></li>
          </ul>
          <img src="/medicine/media/production/medicine/images/lws/photo.jpg" alt="Clinic" />
          <script>alert("ignore");</script>
        </div>
      </div>
    </main>
  </div>
  <footer><p>Memorial University Footer</p></footer>
</body>
</html>
"""


class TestUrlAndSlugHelpers(unittest.TestCase):
    """Verify URL normalization, subtree boundary checks, and T4 slug sanitization."""

    def test_normalize_url_forces_https_and_strips_fragment_and_query(self):
        raw = "http://www.mun.ca/medicine/administrative-departments/learner-well-being-and-success/about-us?foo=1#top"
        expected = (
            "https://www.mun.ca/medicine/administrative-departments/"
            "learner-well-being-and-success/about-us/"
        )
        self.assertEqual(normalize_url(raw), expected)

    def test_normalize_url_preserves_file_without_trailing_slash(self):
        raw = "https://www.mun.ca/medicine/media/lws/Guide.pdf"
        self.assertEqual(normalize_url(raw), raw)

    def test_subtree_boundary(self):
        self.assertTrue(is_in_lws_subtree(LWS_ROOT_URL))
        self.assertTrue(is_in_lws_subtree(LWS_ROOT_URL + "well-being/"))
        self.assertFalse(is_in_lws_subtree("https://www.mun.ca/medicine/admissions/"))
        self.assertFalse(
            is_in_lws_subtree("https://www.mun.ca/medicine/faculty-and-staff-resources/mentorship/")
        )
        self.assertFalse(is_in_lws_subtree("https://www.carms.ca/"))

    def test_crawlable_html_excludes_documents_and_mailto(self):
        self.assertTrue(is_crawlable_html_url(LWS_ROOT_URL + "about-us/"))
        self.assertFalse(is_crawlable_html_url(LWS_ROOT_URL + "form.pdf"))
        self.assertFalse(is_crawlable_html_url("mailto:lws@mun.ca"))
        self.assertFalse(is_crawlable_html_url("tel:7098646373"))
        self.assertFalse(is_crawlable_html_url("https://www.mun.ca/medicine/admissions/"))

    def test_sanitize_slug_removes_ampersands_commas_and_parentheses(self):
        self.assertEqual(sanitize_slug("Academics & Well-Being"), "academics-and-well-being")
        self.assertEqual(
            sanitize_slug("Policies, Procedures & Professionalism (UGME)"),
            "policies-procedures-and-professionalism-ugme",
        )
        self.assertEqual(sanitize_slug("Procurement Cards (P-Cards)   "), "procurement-cards-p-cards")


class TestScraperExtraction(unittest.TestCase):
    """Verify MUN T4 DOM extraction, link absolutization, and sidebar parsing."""

    def test_extract_page_data_uses_page_title_and_strips_chrome(self):
        page_url = LWS_ROOT_URL + "career-advising/physician-shadowing/"
        data = extract_page_data(SAMPLE_T4_HTML, page_url)

        self.assertEqual(data["legacy_title"], "Physician Shadowing")
        self.assertEqual(
            data["legacy_breadcrumb"],
            "Learner Well-Being and Success > Career Advising > Physician Shadowing",
        )
        self.assertNotIn("Faculty of Medicine", data["body_html"])
        self.assertNotIn("Memorial University Footer", data["body_html"])
        self.assertNotIn("<script>", data["body_html"])

        # Relative URLs resolved to absolute MUN URLs
        self.assertIn(
            'href="https://www.mun.ca/medicine/media/production/medicine/documents/lws/Shadowing-Form.pdf"',
            data["body_html"],
        )
        self.assertIn(
            f'href="{LWS_ROOT_URL}career-advising/physician-shadowing/learner-faqs/"',
            data["body_html"],
        )
        self.assertIn('href="mailto:lws@mun.ca"', data["body_html"])
        self.assertIn('href="https://www.carms.ca/"', data["body_html"])
        self.assertIn(
            'src="https://www.mun.ca/medicine/media/production/medicine/images/lws/photo.jpg"',
            data["body_html"],
        )

        # Outbound link classification
        kinds = {link["href"]: link["kind"] for link in data["outbound_links"]}
        self.assertEqual(kinds["mailto:lws@mun.ca"], "mailto")
        self.assertEqual(kinds["tel:7098646373"], "tel")
        self.assertEqual(kinds["https://www.carms.ca/"], "external")
        self.assertEqual(
            kinds["https://www.mun.ca/medicine/media/production/medicine/documents/lws/Shadowing-Form.pdf"],
            "document",
        )
        self.assertEqual(
            kinds[f"{LWS_ROOT_URL}career-advising/physician-shadowing/learner-faqs/"],
            "internal_lws",
        )

    def test_html_to_markdown_preserves_structure_and_links(self):
        page_url = LWS_ROOT_URL + "career-advising/physician-shadowing/"
        data = extract_page_data(SAMPLE_T4_HTML, page_url)
        md = html_to_markdown(data["body_html"])
        self.assertIn("## Overview", md)
        self.assertIn("[lws@mun.ca](mailto:lws@mun.ca)", md)
        self.assertIn("[CaRMS External](https://www.carms.ca/)", md)

    def test_extract_lws_sidebar_entries_captures_duplicates_and_external_pointers(self):
        page_url = LWS_ROOT_URL + "career-advising/physician-shadowing/"
        entries = extract_lws_sidebar_entries(SAMPLE_T4_HTML, page_url)
        paths_by_url = {}
        for item in entries:
            paths_by_url.setdefault(item["url"], []).append(item["menu_path"])

        shadowing_url = LWS_ROOT_URL + "career-advising/physician-shadowing/"
        self.assertEqual(len(paths_by_url[shadowing_url]), 2)
        self.assertIn("Career Advising > Phase 1 > Physician Shadowing", paths_by_url[shadowing_url])
        self.assertIn("Career Advising > Physician Shadowing", paths_by_url[shadowing_url])

        mentorship_url = "https://www.mun.ca/medicine/faculty-and-staff-resources/mentorship/"
        self.assertIn(mentorship_url, paths_by_url)
        self.assertEqual(paths_by_url[mentorship_url], ["Mentorship"])


if __name__ == "__main__":
    unittest.main()

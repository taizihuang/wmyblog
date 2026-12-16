from __future__ import annotations

import unittest
from pathlib import Path

from bs4 import BeautifulSoup


SEARCH_PAGE = Path(__file__).resolve().parent.parent / "search" / "index.html"
SEARCH_SCRIPT = Path(__file__).resolve().parent.parent / "search" / "search.js"
SEARCH_STYLES = Path(__file__).resolve().parent.parent / "search" / "search.css"


class SearchPageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.page = SEARCH_PAGE.read_text(encoding="utf-8")
        self.soup = BeautifulSoup(self.page, "lxml")

    def test_search_page_uses_shared_layout(self) -> None:
        title = self.soup.select_one("header.PAGE_HEADER .PAGE_TITLE")
        self.assertIsNotNone(title)
        self.assertEqual(title.get_text(), "博客搜索")

        nav_link = self.soup.select_one(
            "nav.SITE_NAV a[aria-current='page']"
        )
        self.assertIsNotNone(nav_link)
        self.assertEqual(nav_link.get("href"), "./index.html")

        stylesheet = self.soup.select_one(
            'link[rel="stylesheet"][href="../html/init.css"]'
        )
        self.assertIsNotNone(stylesheet)
        self.assertIsNotNone(
            self.soup.select_one(
                'link[rel="stylesheet"][href="search.css"]'
            )
        )
        self.assertNotIn("fSelect.css", self.page)

    def test_search_controls_are_kept(self) -> None:
        for element_id in (
            "search-input",
            "source",
            "startDate",
            "endDate",
            "post_li",
            "annotation_li",
            "transcript_li",
            "reply_li",
        ):
            with self.subTest(element_id=element_id):
                self.assertIsNotNone(self.soup.find(id=element_id))
        self.assertIsNotNone(self.soup.select_one(".category"))
        self.assertIsNotNone(self.soup.find(id="search-tag-groups"))
        self.assertIsNone(self.soup.select_one(".SEARCH_LEGEND"))

    def test_search_results_use_shared_tag_control_markup(self) -> None:
        script = SEARCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("function formatTagControl", script)
        self.assertIn('class="tag with-pills"', script)
        self.assertIn('class="tag-pill"', script)
        self.assertIn('class="tag-edit-input"', script)
        self.assertIn("function searchContent", script)

    def test_search_scrolls_to_results_after_loading(self) -> None:
        script = SEARCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("function scrollToResults", script)
        self.assertIn("scrollIntoView", script)
        self.assertIn('getElementById("search-result")', script)
        self.assertIn("return $.ajax", script)
        self.assertIn("return searchContent", script)

        styles = SEARCH_STYLES.read_text(encoding="utf-8")
        self.assertIn("#search-result", styles)
        self.assertIn("scroll-margin-top: 72px", styles)

    def test_search_results_have_copy_link_anchors(self) -> None:
        self.assertIsNotNone(
            self.soup.select_one('script[src="../html/anchor.js"]')
        )
        script = SEARCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIn('class="ANCHOR"', script)
        self.assertIn('aria-label="${anchor_label}"', script)
        self.assertIn('aria-label="复制留言链接"', script)
        self.assertIn("function resultAnchor", script)
        self.assertIn('hasOwnProperty.call(item, "anchor")', script)
        self.assertIn('type === "访谈章节"', script)
        self.assertIn(
            "return item.title || item.anchor || item.md5 || \"\"", script
        )


if __name__ == "__main__":
    unittest.main()

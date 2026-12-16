from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from wmyblog.config import Paths
from wmyblog.site import SiteBuilder
from wmyblog.storage import write_json, write_pickle


class ArticleNavigationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.paths = Paths(Path(self.temp.name))
        self.paths.data_dir.mkdir(parents=True)
        self.paths.ensure_output_dirs()

        write_pickle(
            pd.DataFrame(
                [
                    {
                        "id": "1",
                        "title": "【戰略】【臺海】測試標題",
                        "art_date": pd.Timestamp("2020-01-01 12:00"),
                        "post": (
                            "<p>Body</p>"
                            "<p>【後註一，2020/01/02】Annotation</p>"
                        ),
                    }
                ]
            ),
            self.paths.article_file,
        )
        write_pickle(
            pd.DataFrame(
                [
                    {
                        "md5": "comment-md5",
                        "comment_date": pd.Timestamp("2020-01-03 04:05"),
                        "id": "1",
                        "comment": "Comment",
                        "reply": "",
                        "nickname": "reader",
                        "first_reply_date": pd.NaT,
                        "latest_reply_date": pd.NaT,
                        "deleted": False,
                    }
                ]
            ),
            self.paths.comment_file,
        )
        write_pickle(
            pd.DataFrame([{"md5": "1_article", "tag": "中国/军事装备"}]),
            self.paths.tag_file,
        )
        write_pickle(pd.DataFrame(), self.paths.guest_file)
        write_pickle(pd.DataFrame(), self.paths.guancha_file)
        write_json(self.paths.title_file, {})
        write_json(self.paths.annotation_date_file, {})
        write_json(self.paths.id_file, {})
        write_json(self.paths.correction_file, {})

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_article_navigation_buttons_and_counts(self) -> None:
        SiteBuilder(self.paths).render_article_pages()
        page = (self.paths.html_dir / "1.html").read_text(encoding="utf-8")

        self.assertIn('<div id="annotations">', page)
        self.assertIn('<h2 id="comments">1 条留言</h2>', page)
        self.assertIn(
            '<a class="ARTICLE_NAV_BTN" href="#annotations">后注(1)</a>',
            page,
        )
        self.assertIn(
            '<a class="ARTICLE_NAV_BTN" href="#comments">留言(1)</a>',
            page,
        )
        self.assertLess(page.index("后注(1)"), page.index("留言(1)"))
        self.assertLess(page.index("留言(1)"), page.index(">顶部</a>"))

    def test_index_uses_tags_from_search_data(self) -> None:
        builder = SiteBuilder(self.paths)
        builder.render_article_pages()
        builder.render_index_page()

        home = BeautifulSoup(
            self.paths.index_file.read_text(encoding="utf-8"), "lxml"
        )
        self.assertIsNone(home.find(id="tag-filter"))
        tag_buttons = home.select("#article-list .ARTICLE_TAG")
        self.assertEqual(
            {button["data-tag"] for button in tag_buttons},
            {"中国", "军事装备"},
        )
        self.assertEqual(
            [button.get_text() for button in tag_buttons],
            ["中国", "军事装备"],
        )
        selected_tags = home.find(id="selected-tags")
        self.assertIsNotNone(selected_tags)
        self.assertTrue(selected_tags.has_attr("hidden"))

        article = home.select_one('#article-list li[data-article="1"]')
        self.assertEqual(
            json.loads(article["data-tags"]), ["中国", "军事装备"]
        )
        self.assertEqual(article["data-title"], "測試標題")
        self.assertEqual(article["data-title-trad"], "測試標題")
        self.assertEqual(article["data-title-simp"], "测试标题")
        self.assertEqual(article.select_one(".title").get_text(), "測試標題")
        self.assertEqual(article["data-date"], "2020-01-01")
        self.assertIsNotNone(home.find(id="title-search"))
        self.assertEqual(home.find(id="article-count").get_text(), "共 1 篇")
        for href in (
            "./html/guestbook.html",
            "./html/guancha.html",
            "https://book.wmyblog.site",
        ):
            item = home.select_one(
                f'#article-list a[href="{href}"]'
            ).find_parent("li")
            self.assertEqual(item.get("data-hide-on-tag-filter"), "1")

if __name__ == "__main__":
    unittest.main()

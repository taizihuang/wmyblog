from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from bs4 import BeautifulSoup

from wmyblog.config import Paths
from wmyblog.extractors import comment2md
from wmyblog.site import SiteBuilder
from wmyblog.storage import read_pickle, write_json, write_pickle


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
            pd.DataFrame(
                [
                    {"md5": "1_article", "tag": "中国/军事装备"},
                    {"md5": "1_note1", "tag": "基础科研/量子技术"},
                    {"md5": comment2md("Comment"), "tag": "政治/美国"},
                ]
            ),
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

    def test_article_tags_are_search_pills(self) -> None:
        SiteBuilder(self.paths).render_article_pages()
        page = BeautifulSoup(
            (self.paths.html_dir / "1.html").read_text(encoding="utf-8"),
            "lxml",
        )
        tags = page.select(".tag.with-pills")
        self.assertEqual(len(tags), 3)
        expected = {
            "1_article": "中国/军事装备",
            "1_note1": "基础科研/量子技术",
            comment2md("Comment"): "政治/美国",
        }
        for container in tags:
            md5 = container["data-md5"]
            self.assertEqual(container["data-tag"], expected[md5])
            pills = container.select(".tag-pill")
            self.assertEqual(
                [pill.get_text() for pill in pills],
                expected[md5].split("/"),
            )
            for pill in pills:
                self.assertEqual(
                    pill["href"],
                    "../search/?include=" + quote(pill.get_text(), safe=""),
                )
            tag_input = container.select_one("input.tag-edit-input")
            self.assertIsNotNone(tag_input)
            self.assertEqual(tag_input["value"], expected[md5])
            self.assertEqual(tag_input["data-md5"], md5)

    def test_article_annotations_and_comments_have_anchor_links(self) -> None:
        SiteBuilder(self.paths).render_article_pages()
        page = BeautifulSoup(
            (self.paths.html_dir / "1.html").read_text(encoding="utf-8"),
            "lxml",
        )

        self.assertEqual(
            page.select_one(
                "#annotations .LI .USER > a.ANCHOR"
            )["href"],
            "#1_note1",
        )
        comment_name = page.select_one(".REPLY_LI .USER .NAME")
        self.assertEqual(
            page.select_one(
                ".REPLY_LI .USER > a.ANCHOR"
            )["href"],
            "#" + comment_name["id"],
        )
        self.assertEqual(
            [anchor.get_text() for anchor in page.select("a.ANCHOR")],
            ["#", "#"],
        )
        self.assertIsNotNone(page.select_one('script[src="anchor.js"]'))

    def test_floor_prefix_removed_from_comments(self) -> None:
        comments = read_pickle(self.paths.comment_file)
        reply_date = pd.Timestamp("2020-01-03 05:00")
        comments.loc[0, "nickname"] = "13樓.\r\nreader"
        comments.loc[0, "reply"] = "Reply"
        comments.loc[0, "first_reply_date"] = reply_date
        comments.loc[0, "latest_reply_date"] = reply_date
        write_pickle(comments, self.paths.comment_file)

        SiteBuilder(self.paths).render_article_pages()
        latest = BeautifulSoup(
            (self.paths.html_dir / "new_comment.html").read_text(
                encoding="utf-8"
            ),
            "lxml",
        )
        article = BeautifulSoup(
            (self.paths.html_dir / "1.html").read_text(encoding="utf-8"),
            "lxml",
        )

        self.assertNotIn("樓.", latest.get_text())
        self.assertIn("測試標題 | reader", latest.get_text())
        self.assertEqual(
            article.select_one(".REPLY_LI .USER .NAME").get_text(),
            "reader",
        )

    def test_guestbook_sorted_by_date_descending(self) -> None:
        entries = [
            ("2020-01-02 08:00", "Older"),
            ("2020-01-04 12:30", "Newest"),
            ("2020-01-03 09:15", "Middle"),
        ]
        write_pickle(
            pd.DataFrame(
                [
                    {
                        "md5": f"guest-{index}",
                        "comment_date": pd.Timestamp(date),
                        "id": "guestbook",
                        "comment": text,
                        "reply": "",
                        "nickname": f"reader-{index}",
                        "first_reply_date": pd.NaT,
                        "latest_reply_date": pd.NaT,
                        "deleted": False,
                        "tag": "",
                    }
                    for index, (date, text) in enumerate(entries, start=1)
                ]
            ),
            self.paths.guest_file,
        )
        write_json(self.paths.title_file, {"guestbook": "訪客簿"})

        SiteBuilder(self.paths).render_guestbook_page()
        page = BeautifulSoup(
            (self.paths.html_dir / "guestbook.html").read_text(
                encoding="utf-8"
            ),
            "lxml",
        )

        self.assertEqual(
            [
                time.get_text()
                for time in page.select(".REPLY_LI > .LI > .USER > .TIME")
            ],
            ["2020-01-04 12:30", "2020-01-03 09:15", "2020-01-02 08:00"],
        )

    def test_page_headers_and_lists_use_shared_layout(self) -> None:
        builder = SiteBuilder(self.paths)
        builder.render_article_pages()
        builder.render_index_page()

        pages = {
            "home": self.paths.index_file.read_text(encoding="utf-8"),
            "article": (self.paths.html_dir / "1.html").read_text(
                encoding="utf-8"
            ),
            "latest": (self.paths.html_dir / "new_comment.html").read_text(
                encoding="utf-8"
            ),
        }
        soups = {
            name: BeautifulSoup(markup, "lxml")
            for name, markup in pages.items()
        }
        for name, soup in soups.items():
            with self.subTest(page=name):
                self.assertIsNotNone(
                    soup.select_one("header.PAGE_HEADER .PAGE_TITLE")
                )

        home = soups["home"]
        self.assertIsNotNone(home.select_one("ul.ARCHIVE_LIST#article-list"))
        self.assertIsNotNone(
            home.select_one("nav.SITE_NAV a[aria-current='page']")
        )

        latest = soups["latest"]
        self.assertEqual(len(latest.select(".REPLY_LI")), 1)
        self.assertIsNotNone(latest.select_one(".RSS_BTN"))
        self.assertIsNotNone(
            latest.select_one("nav.SITE_NAV a[aria-current='page']")
        )

        article = soups["article"]
        self.assertNotIn("fSelect.css", pages["article"])
        self.assertIsNotNone(article.select_one("header.PAGE_HEADER .PAGE_META"))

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
        article_main = article.select_one(".ARTICLE_MAIN")
        self.assertIsNotNone(article_main)
        self.assertEqual(
            [child.get("class") for child in article_main.find_all(recursive=False)],
            [["ARTICLE_TITLE_ROW"]],
        )
        title_row = article.select_one(".ARTICLE_TITLE_ROW")
        self.assertIsNotNone(title_row)
        self.assertEqual(
            [child.get("class") for child in title_row.find_all(recursive=False)],
            [["TIME"], ["title"], ["ARTICLE_TAGS"]],
        )
        date_box = title_row.select_one(".TIME")
        self.assertIsNotNone(date_box)
        self.assertEqual(date_box.get_text(), "2020-01-01")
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

    def test_search_comments_sorted_by_date_and_md5(self) -> None:
        texts = ["Z comment", "A comment", "M comment"]
        comments = pd.DataFrame(
            [
                {
                    "md5": comment2md(text),
                    "comment_date": pd.Timestamp("2020-01-03 04:05"),
                    "id": "1",
                    "comment": text,
                    "reply": "",
                    "nickname": "reader",
                    "first_reply_date": pd.NaT,
                    "latest_reply_date": pd.NaT,
                    "deleted": False,
                }
                for text in texts
            ]
        )
        write_pickle(comments, self.paths.comment_file)
        SiteBuilder(self.paths).render_article_pages()

        payload = json.loads(
            (self.paths.search_dir / "comment.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            [record["md5"] for record in payload["comment"]],
            sorted(comment2md(text) for text in texts),
        )

    def test_search_json_files_are_git_diff_friendly(self) -> None:
        SiteBuilder(self.paths).render_article_pages()

        for name in ("article", "annotation", "comment"):
            with self.subTest(name=name):
                text = (
                    self.paths.search_dir / f"{name}.json"
                ).read_text(encoding="utf-8")
                self.assertTrue(text.startswith("{\n"))
                self.assertIn('\n    "', text)
                self.assertGreater(text.count("\n"), 1)

if __name__ == "__main__":
    unittest.main()

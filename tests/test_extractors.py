from __future__ import annotations

import datetime
import unittest

from bs4 import BeautifulSoup

from wmyblog.extractors import (
    comment2md,
    extract_article,
    extract_comments,
    extract_guestbook_comments,
    format_guancha_date,
)


class CommentIdTests(unittest.TestCase):
    def test_line_break_markup_is_ignored(self) -> None:
        self.assertEqual(comment2md("a<br>b"), comment2md("a\nb"))
        self.assertEqual(comment2md("a\r\nb"), comment2md("ab"))


class GuanchaDateTests(unittest.TestCase):
    def test_relative_minutes(self) -> None:
        now = datetime.datetime(2026, 12, 16, 12, 0)
        self.assertEqual(
            format_guancha_date("5分钟前", now), "2026-12-16 11:55"
        )

    def test_relative_hours(self) -> None:
        now = datetime.datetime(2026, 12, 16, 12, 0)
        self.assertEqual(
            format_guancha_date("3小时前", now), "2026-12-16 09:00"
        )

    def test_yesterday(self) -> None:
        now = datetime.datetime(2026, 1, 2, 12, 0)
        self.assertEqual(format_guancha_date("昨天 10:00", now), "2026-01-01 10:00")

    def test_month_day_rolls_over_new_year(self) -> None:
        now = datetime.datetime(2026, 1, 2, 12, 0)
        self.assertEqual(
            format_guancha_date("12-31 23:00", now), "2025-12-31 23:00"
        )

    def test_full_date_is_unchanged(self) -> None:
        value = "2025-05-28 03:54"
        self.assertEqual(format_guancha_date(value), value)


class ArticleExtractionTests(unittest.TestCase):
    def test_title_date_body_and_links(self) -> None:
        html = """
        <html><body>
          <div class="article_topic">A title</div>
          <div class="DATE">发表日期 : 2020-01-02 03:04</div>
          <div id="article_show_content">
            <p>body
              <a href="https://blog.udn.com/MengyuanWang/123">local article</a>
              <a href="https://example.com/wmyblog/foo">mirror page</a>
            </p>
          </div>
          <div class="REPLY_LI">comments to remove</div>
        </body></html>
        """
        record = extract_article(BeautifulSoup(html, "lxml"), "123")
        self.assertEqual(record["id"], "123")
        self.assertEqual(record["title"], "A title")
        self.assertEqual(str(record["art_date"]), "2020-01-02 03:04:00")
        self.assertNotIn("REPLY_LI", record["post"])
        self.assertIn('href="123.html"', record["post"])
        self.assertIn('href="foo"', record["post"])


class CommentExtractionTests(unittest.TestCase):
    def test_comment_with_reply(self) -> None:
        html = """
        <div id="response_head"></div>
        <div id="rep1">
          <div class="rp5">A comment</div>
          <div class="rp2">A reader</div>
          <div class="rp4">2020/01/02 03:04</div>
          <div class="rp">A reply</div>
          <div class="prt">王孟源 於 2020/01/03 04:05 回覆</div>
        </div>
        """
        records = extract_comments(BeautifulSoup(html, "lxml"), "123")
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["comment"], "A comment")
        self.assertEqual(record["reply"], "A reply")
        self.assertEqual(record["nickname"], "A reader")
        self.assertEqual(str(record["first_reply_date"]), "2020-01-03 04:05:00")
        self.assertEqual(record["md5"], comment2md("A comment"))

    def test_article_without_comments_yields_placeholder(self) -> None:
        records = extract_comments(BeautifulSoup("<p>no comments</p>", "lxml"), "123")
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["comment_date"] is not None)
        self.assertEqual(records[0]["md5"], "")
        self.assertTrue(records[0]["deleted"] is False)


class GuestbookExtractionTests(unittest.TestCase):
    def test_guestbook_record(self) -> None:
        html = """
        <dt>
          <div class="rp5">Guest message</div>
          <div class="rp2">Visitor</div>
          <div class="rp4">2020/01/02 03:04</div>
        </dt>
        """
        records = extract_guestbook_comments(BeautifulSoup(html, "lxml"))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], "guestbook")
        self.assertEqual(records[0]["nickname"], "Visitor")


if __name__ == "__main__":
    unittest.main()

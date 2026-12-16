from __future__ import annotations

import datetime
import unittest

import pandas as pd

from wmyblog.comments import (
    CommentFormatter,
    extract_annotation_date,
    merge_comment_tag,
    strip_floor_prefix,
    update_comment_records,
)
from wmyblog.extractors import comment2md

COMMENT_COLUMNS = [
    "md5",
    "comment_date",
    "id",
    "comment",
    "reply",
    "nickname",
    "first_reply_date",
    "latest_reply_date",
    "deleted",
]


def comment_row(
    md5: str,
    day: int,
    comment: str,
    *,
    first_reply_day: int | None = None,
    deleted: bool = False,
) -> dict:
    date = pd.Timestamp(datetime.datetime(2020, 1, day, 3, 4))
    first_reply = pd.Timestamp(
        datetime.datetime(2020, 1, first_reply_day or day, 3, 4)
    )
    return {
        "md5": md5,
        "comment_date": date,
        "id": "1",
        "comment": comment,
        "reply": "",
        "nickname": "reader",
        "first_reply_date": first_reply,
        "latest_reply_date": first_reply,
        "deleted": deleted,
    }


class NicknameTests(unittest.TestCase):
    def test_strips_udn_floor_prefix(self) -> None:
        self.assertEqual(
            strip_floor_prefix("13樓. 百年未有之大變局"),
            "百年未有之大變局",
        )
        self.assertEqual(
            strip_floor_prefix("158樓.\r\npedagogicM"),
            "pedagogicM",
        )
        self.assertEqual(
            strip_floor_prefix("百年未有之大變局"),
            "百年未有之大變局",
        )


class MergeCommentTagTests(unittest.TestCase):
    def test_keeps_latest_tag_and_filters_spam_window(self) -> None:
        spam_date = pd.Timestamp(datetime.datetime(2023, 11, 24, 12, 0))
        comments = pd.DataFrame(
            [
                comment_row("a", 1, "alpha", first_reply_day=1),
                comment_row("b", 2, "beta", first_reply_day=2),
                comment_row("c", 3, "gamma", first_reply_day=3),
            ],
            columns=COMMENT_COLUMNS,
        )
        comments.loc[1, "first_reply_date"] = spam_date
        comments.loc[1, "latest_reply_date"] = spam_date

        alpha_md5 = comment2md("alpha")
        tags = pd.DataFrame(
            [
                {"md5": alpha_md5, "tag": "new"},
                {"md5": alpha_md5, "tag": "old"},
            ]
        )
        merged = merge_comment_tag(comments, tags)
        self.assertEqual(list(merged["comment"]), ["alpha", "gamma"])
        self.assertEqual(list(merged["tag"]), ["new", "empty/"])
        self.assertEqual(merged.loc[0, "md5"], alpha_md5)


class UpdateCommentTests(unittest.TestCase):
    def test_marks_disappeared_comments_and_keeps_older_rows(self) -> None:
        old = pd.DataFrame(
            [
                comment_row("m1", 1, "one"),
                comment_row("m2", 2, "two"),
                comment_row("m3", 3, "three"),
                comment_row("m4", 4, "four"),
            ],
            columns=COMMENT_COLUMNS,
        )
        fresh = pd.DataFrame(
            [
                comment_row("m3", 3, "three"),
                comment_row("m5", 5, "five"),
            ],
            columns=COMMENT_COLUMNS,
        )
        updated = update_comment_records(old, fresh, ["1"])
        by_md5 = updated.set_index("md5")
        self.assertFalse(bool(by_md5.loc["m1", "deleted"]))
        self.assertFalse(bool(by_md5.loc["m2", "deleted"]))
        self.assertTrue(bool(by_md5.loc["m4", "deleted"]))
        self.assertFalse(bool(by_md5.loc["m5", "deleted"]))
        self.assertEqual(len(updated), 5)

    def test_sorts_same_date_comments_by_md5(self) -> None:
        old = pd.DataFrame(
            [
                comment_row("b", 1, "second"),
                comment_row("a", 1, "first"),
            ],
            columns=COMMENT_COLUMNS,
        )
        fresh = pd.DataFrame(columns=COMMENT_COLUMNS)
        updated = update_comment_records(old, fresh, ["1"])
        self.assertEqual(list(updated["md5"]), ["a", "b"])

    def test_all_comments_disappearing_marks_article_deleted(self) -> None:
        old = pd.DataFrame(
            [comment_row("m1", 1, "one")], columns=COMMENT_COLUMNS
        )
        fresh = pd.DataFrame(columns=COMMENT_COLUMNS)
        updated = update_comment_records(old, fresh, ["1"])
        self.assertTrue(bool(updated.loc[0, "deleted"]))


class CommentFormatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.articles = pd.DataFrame(
            [
                {
                    "id": "1",
                    "title": "Fallback title",
                    "art_date": pd.Timestamp("2020-01-01 12:00"),
                }
            ]
        )
        self.tags = pd.DataFrame(columns=["md5", "tag"])
        self.formatter = CommentFormatter(self.articles, self.tags, {}, {})

    def test_html_formatting_and_reply_link(self) -> None:
        frame = pd.DataFrame(
            [
                {
                    "id": "1",
                    "comment": "a\nb",
                    "reply": "r\nx",
                    "nickname": "N\u3000ame",
                    "comment_date": pd.Timestamp("2021-01-02 03:04"),
                    "first_reply_date": pd.Timestamp("2021-01-03 04:05"),
                    "latest_reply_date": pd.Timestamp("2021-01-04 05:06"),
                    "md5": "m1",
                    "tag": "tag。x、y",
                    "deleted": True,
                }
            ]
        )
        records = self.formatter.format_comments(frame)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record.comment, "<strike>a<br><br>b</strike>")
        self.assertEqual(record.nickname, "Fallback title | N ame")
        self.assertEqual(record.date, "2021-01-02 03:04")
        self.assertEqual(record.reply_date, "2021-01-04 05:06")
        self.assertEqual(record.tag, "tag/x/y")
        self.assertIn("2021-01-04 05:06 修改", record.reply)
        self.assertTrue(record.deleted)

    def test_comment_nickname_strips_floor_prefix(self) -> None:
        frame = pd.DataFrame(
            [
                {
                    "id": "1",
                    "comment": "comment",
                    "reply": "",
                    "nickname": "13樓.\r\n百年未有之大變局",
                    "comment_date": pd.Timestamp("2021-01-02 03:04"),
                    "first_reply_date": pd.NaT,
                    "latest_reply_date": pd.NaT,
                    "md5": "m1",
                    "tag": "empty/",
                    "deleted": False,
                }
            ]
        )
        record = self.formatter.format_comments(frame)[0]
        self.assertEqual(
            record.nickname,
            "Fallback title | 百年未有之大變局",
        )

    def test_block_html_newlines_do_not_create_extra_breaks(self) -> None:
        frame = pd.DataFrame(
            [
                {
                    "id": "1",
                    "comment": "plain\ncomment",
                    "reply": "<p>first</p>\n<p>second</p>",
                    "nickname": "reader",
                    "comment_date": pd.Timestamp("2021-01-02 03:04"),
                    "first_reply_date": pd.Timestamp("2021-01-03 04:05"),
                    "latest_reply_date": pd.Timestamp("2021-01-03 04:05"),
                    "md5": "m1",
                    "tag": "empty/",
                    "deleted": False,
                }
            ]
        )
        record = self.formatter.format_comments(frame)[0]
        self.assertEqual(record.comment, "plain<br><br>comment")
        self.assertTrue(record.reply.startswith("<p>first</p> <p>second</p>"))
        self.assertNotIn("</p><br><br>", record.reply)
        self.assertNotIn("<br><p>", record.reply)

    def test_post_and_notes_use_title_fallback_and_dates(self) -> None:
        tags = pd.DataFrame(
            [
                {"md5": "1_article", "tag": "post/tag"},
                {"md5": "1_note2", "tag": "note/tag"},
            ]
        )
        formatter = CommentFormatter(
            self.articles, tags, {}, {"1_note2": "2022-02-02"}
        )
        post, notes = formatter.post_and_notes(
            "1",
            "<p>body</p>",
            ["<p>【後註】2015/04/04 first</p>", "<p>second</p>"],
        )
        self.assertEqual(post.title, "Fallback title")
        self.assertEqual(post.date, "2020-01-01 12:00:00")
        self.assertEqual(post.tag, "post/tag")
        self.assertEqual(notes[0].date, "2015-04-04")
        self.assertEqual(notes[0].tag, "/empty")
        self.assertEqual(notes[1].date, "2022-02-02")
        self.assertEqual(notes[1].tag, "note/tag")

    def test_annotation_date_fallbacks(self) -> None:
        self.assertEqual(extract_annotation_date("【後註】2015/04/04 text"), "2015-04-04")
        self.assertEqual(extract_annotation_date("【後註】20150404 text"), "2015-04-04")
        self.assertEqual(extract_annotation_date("no date here"), "2000-01-01")


if __name__ == "__main__":
    unittest.main()

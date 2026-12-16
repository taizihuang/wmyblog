from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from wmyblog.config import Paths
from wmyblog.storage import read_pickle, write_pickle
from wmyblog.udn import download_articles, get_comment_ids


class FakeResponse:
    status_code = 200
    text = ""

    def __init__(self, content: bytes) -> None:
        self.content = content


class FakeSession:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.urls: list[str] = []

    def get(self, url: str, **kwargs) -> FakeResponse:
        self.urls.append(url)
        return FakeResponse(self.content)


class CommentIdTests(unittest.TestCase):
    def test_recent_and_unanswered_articles_are_combined(self) -> None:
        comments = pd.DataFrame(
            [
                {
                    "id": "111",
                    "reply": "",
                    "deleted": False,
                    "comment_date": pd.Timestamp("2026-12-01"),
                },
                {
                    "id": "999",
                    "reply": "",
                    "deleted": False,
                    "comment_date": pd.Timestamp("2026-12-01"),
                },
                {
                    "id": "888",
                    "reply": "",
                    "deleted": False,
                    "comment_date": pd.Timestamp("2025-01-01"),
                },
            ]
        )
        session = FakeSession(
            b"<dl>"
            b'<dt><a href="/MengyuanWang/111">a</a></dt>'
            b'<dt><a href="/MengyuanWang/222">b</a></dt>'
            b"</dl>"
        )
        ids = get_comment_ids(session, comments, unreplied_since="2026-09-01")
        self.assertEqual(ids, ["111", "222", "999"])
        self.assertEqual(len(session.urls), 1)


class ArticleDownloadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.paths = Paths(Path(self.temp.name))
        self.paths.data_dir.mkdir(parents=True)
        self.paths.page_dir.mkdir(parents=True)
        self.paths.html_dir.mkdir(parents=True)

    def tearDown(self) -> None:
        self.temp.cleanup()

    @staticmethod
    def _page(title: str, body: str) -> str:
        return (
            "<html><body>"
            f'<div class="article_topic">{title}</div>'
            '<div class="DATE">发表日期 : 2020-01-02 03:04</div>'
            f'<div id="article_show_content"><p>{body}</p></div>'
            "</body></html>"
        )

    def test_saved_page_replaces_existing_and_adds_new_articles(self) -> None:
        write_pickle(
            pd.DataFrame(
                [
                    {
                        "id": "1",
                        "title": "old",
                        "art_date": pd.Timestamp("2020-01-01"),
                        "post": "<p>old</p>",
                    }
                ]
            ),
            self.paths.article_file,
        )
        (self.paths.page_dir / "1.html").write_text(
            self._page("New title", "new body"), encoding="utf-8"
        )
        (self.paths.page_dir / "2.html").write_text(
            self._page("Second title", "second body"), encoding="utf-8"
        )

        frame = download_articles(self.paths)
        self.assertEqual(list(frame["id"]), ["1", "2"])
        row = frame.loc[frame["id"] == "2"].iloc[0]
        self.assertEqual(row["title"], "Second title")
        self.assertIn("second body", row["post"])
        self.assertTrue((self.paths.article_file).exists())
        stored = read_pickle(self.paths.article_file)
        self.assertEqual(len(stored), 2)


if __name__ == "__main__":
    unittest.main()

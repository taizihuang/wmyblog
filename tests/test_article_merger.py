from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from wmyblog.article_merger import ArticleMerger
from wmyblog.config import Paths
from wmyblog.storage import write_json, write_pickle


class ArticleMergerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.paths = Paths(self.root)
        self.paths.data_dir.mkdir(parents=True)
        self.paths.ct_dir.mkdir(parents=True)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_articles(self, rows: list[dict]) -> None:
        write_pickle(pd.DataFrame(rows), self.paths.article_file)

    def test_udn_article_localizes_images_and_splits_annotations(self) -> None:
        self._write_articles(
            [
                {
                    "id": "1",
                    "title": "Title",
                    "art_date": pd.Timestamp("2020-01-01"),
                    "post": (
                        '<div id="article_show_content">'
                        '<img src="https://example.com/img/a.png"/>'
                        "<p>Body</p>"
                        "<p>【後註】2015/04/04 note</p>"
                        "</div>"
                    ),
                }
            ]
        )
        write_json(self.paths.id_file, {})
        write_json(
            self.paths.correction_file,
            {"1": [{"original": "Body", "correction": "Corrected"}]},
        )

        post, notes = ArticleMerger(self.paths).split("1")
        self.assertIn('src="./img/a.png"', post)
        self.assertIn("<p>Corrected</p>", post)
        self.assertNotIn("【後註】", post)
        self.assertEqual(notes, ["<p>【後註】2015/04/04 note</p>"])

    def test_ct_article_uses_old_snapshot(self) -> None:
        self._write_articles(
            [
                {
                    "id": "2",
                    "title": "Title",
                    "art_date": pd.Timestamp("2020-01-01"),
                    "post": "<p>New body</p>",
                }
            ]
        )
        write_json(self.paths.id_file, {"2": "old2"})
        write_json(self.paths.correction_file, {})
        (self.paths.ct_dir / "old2.html").write_text(
            '<div class="articlebox"><p>Old body</p>'
            "<p>【後註】Old note</p></div>",
            encoding="utf-8",
        )

        post, notes = ArticleMerger(self.paths).split("2")
        self.assertEqual(post, "<p>Old body</p>")
        self.assertEqual(notes, ["<p>【後註】Old note</p>"])


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from bs4 import BeautifulSoup

from wmyblog.config import Paths
from wmyblog.podcast import render_podcast
from wmyblog.storage import write_json, write_pickle
from wmyblog.transcripts import (
    TranscriptRenderer,
    add_timestamps,
    extract_script,
    select_latest_keys,
)


class TranscriptExtractionTests(unittest.TestCase):
    def test_extract_script_uses_first_text_command_per_array(self) -> None:
        doc = (
            'x"commands":[{"ty":"is"},{"s":"hello"},{"s":"ignored"}]y'
            '"commands":[{"s":" world"}]z'
        )
        self.assertEqual(extract_script(doc), "hello world")

    def test_add_timestamps(self) -> None:
        content = "<br>史东 00:38<br>hello<br>王孟源 01:02:03<br>"
        result = add_timestamps(content)
        self.assertIn('<a onclick="seek(38)">史东 00:38</a>', result)
        self.assertIn('<a onclick="seek(3723)">王孟源 01:02:03</a>', result)

    def test_select_latest_keys(self) -> None:
        info = {"a": {}, "b": {}, "c": {}}
        self.assertEqual(select_latest_keys(info, 2), ["b", "c"])
        self.assertEqual(select_latest_keys(info, 0), ["a", "b", "c"])


class TranscriptRenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.paths = Paths(self.root)
        self.paths.data_dir.mkdir(parents=True)
        self.paths.ensure_output_dirs()

        key = "200101[test]"
        doc_id = "doc1"
        self.url = f"https://docs.google.com/document/d/{doc_id}/edit"
        self.paths.transcript_info_file.write_text(
            json.dumps({key: {"name": f"{key}《Title》", "id": doc_id}}),
            encoding="utf-8",
        )
        self.paths.podcast_url_file.write_text(
            json.dumps({key: "https://example.com/audio.mp3"}),
            encoding="utf-8",
        )
        write_pickle(
            pd.DataFrame(
                [
                    {
                        "url": self.url,
                        "response": (
                            '"commands":[{"s":"\\n<h2>Intro</h2>\\nBody"}]'
                        ).encode(),
                        "status": 200,
                    }
                ]
            ),
            self.paths.transcript_file,
        )
        write_pickle(
            pd.DataFrame(
                [
                    {
                        "md5": "200101[test]_Intro",
                        "tag": "基础科研/量子技术",
                    }
                ]
            ),
            self.paths.tag_file,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_render_pages_and_search(self) -> None:
        renderer = TranscriptRenderer(self.paths)
        renderer.render_all()

        page = (self.paths.html_dir / "200101[test].html").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            '<h2 id="Intro" onclick="scrollPage(\'toc\')">'
            '<a class="ANCHOR" href="#Intro" '
            'onclick="event.stopPropagation()" '
            'aria-label="复制章节链接" title="复制章节链接">#</a>'
            "Intro</h2>",
            page,
        )
        self.assertIn('<a onclick="scrollPage(\'Intro\')">Intro</a>', page)
        self.assertTrue((self.paths.html_dir / "transcript.html").exists())
        index = BeautifulSoup(
            (self.paths.html_dir / "transcript.html").read_text(
                encoding="utf-8"
            ),
            "lxml",
        )
        self.assertIsNotNone(
            index.select_one("header.PAGE_HEADER .PAGE_TITLE")
        )
        self.assertIsNotNone(index.select_one(".RSS_BTN"))
        self.assertIsNotNone(index.select_one("ul.ARCHIVE_LIST"))

        soup = BeautifulSoup(page, "lxml")
        self.assertIsNotNone(soup.select_one('script[src="anchor.js"]'))
        self.assertIsNotNone(
            soup.select_one("header.PAGE_HEADER .PAGE_TITLE")
        )
        self.assertIsNotNone(
            soup.select_one("nav.SITE_NAV a[aria-current='page']")
        )
        tags = soup.select(".tag.with-pills")
        self.assertEqual(len(tags), 1)
        container = tags[0]
        self.assertEqual(container["data-md5"], "200101[test]_Intro")
        self.assertEqual(container["data-tag"], "基础科研/量子技术")
        pills = container.select(".tag-pill")
        self.assertEqual(
            [pill.get_text() for pill in pills], ["基础科研", "量子技术"]
        )
        for pill in pills:
            self.assertEqual(
                pill["href"],
                "../search/?include=" + quote(pill.get_text(), safe=""),
            )
        tag_input = container.select_one("input.tag-edit-input")
        self.assertIsNotNone(tag_input)
        self.assertEqual(tag_input["value"], "基础科研/量子技术")
        self.assertEqual(tag_input["data-md5"], "200101[test]_Intro")

        data = json.loads(
            (self.paths.search_dir / "transcript.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(data["transcript"]), 2)
        self.assertEqual(data["transcript"][1]["title"], "Intro")
        self.assertEqual(data["transcript"][0]["anchor"], "Intro")
        self.assertEqual(data["transcript"][1]["anchor"], "Intro")
        self.assertEqual(
            data["transcript"][1]["md5"], "200101[test]_Intro"
        )

    def test_podcast_feed(self) -> None:
        render_podcast(self.paths)
        podcast = (self.paths.podcast_dir / "podcast.xml").read_text(
            encoding="utf-8"
        )
        self.assertIn("https://example.com/audio.mp3", podcast)
        self.assertIn("《Title》", podcast)


if __name__ == "__main__":
    unittest.main()

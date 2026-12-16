from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from wmyblog.config import Paths
from wmyblog.storage import read_pickle, write_pickle
from wmyblog.tags import update_tag


class UpdateTagTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.paths = Paths(Path(self.temp.name))
        self.paths.data_dir.mkdir(parents=True)
        write_pickle(
            pd.DataFrame(
                [
                    {"md5": "a", "tag": "old-a"},
                    {"md5": "a", "tag": "older-a"},
                    {"md5": "b", "tag": "old-b"},
                ]
            ),
            self.paths.tag_file,
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_updates_every_row_with_the_same_key(self) -> None:
        updated = update_tag(self.paths, "a", "new-a")
        self.assertEqual(
            list(updated.loc[updated["md5"] == "a", "tag"]),
            ["new-a", "new-a"],
        )
        self.assertEqual(
            list(updated.loc[updated["md5"] == "b", "tag"]), ["old-b"]
        )
        stored = read_pickle(self.paths.tag_file)
        self.assertEqual(
            list(stored.loc[stored["md5"] == "a", "tag"]),
            ["new-a", "new-a"],
        )

    def test_adds_a_new_key(self) -> None:
        updated = update_tag(self.paths, "c", "new-c")
        self.assertEqual(
            list(updated.loc[updated["md5"] == "c", "tag"]), ["new-c"]
        )
        self.assertEqual(len(updated), 4)

    def test_creates_the_table_when_missing(self) -> None:
        self.paths.tag_file.unlink()
        updated = update_tag(self.paths, "c", "new-c")
        self.assertEqual(list(updated["md5"]), ["c"])
        self.assertEqual(list(updated["tag"]), ["new-c"])


if __name__ == "__main__":
    unittest.main()

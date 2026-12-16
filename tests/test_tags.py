from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from wmyblog.config import Paths
from wmyblog.storage import read_pickle, write_pickle
from wmyblog.tags import load_tags, migrate_tags, update_tag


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
        self.assertTrue(pd.notna(updated.loc[0, "created_date"]))

    def test_legacy_rows_share_one_created_date(self) -> None:
        tags = load_tags(self.paths)
        self.assertIn("created_date", tags.columns)
        self.assertTrue(pd.notna(tags["created_date"]).all())
        self.assertEqual(tags["created_date"].nunique(), 1)

    def test_new_rows_get_a_new_created_date(self) -> None:
        updated = update_tag(self.paths, "c", "new-c")
        old_dates = updated.loc[updated["md5"] != "c", "created_date"]
        new_date = updated.loc[updated["md5"] == "c", "created_date"].iloc[0]
        self.assertEqual(old_dates.nunique(), 1)
        self.assertGreater(new_date, old_dates.iloc[0])

    def test_updating_a_tag_refreshes_created_date(self) -> None:
        updated = update_tag(self.paths, "a", "new-a")
        changed = updated.loc[updated["md5"] == "a", "created_date"]
        untouched = updated.loc[updated["md5"] == "b", "created_date"].iloc[0]
        self.assertEqual(changed.nunique(), 1)
        self.assertGreater(changed.iloc[0], untouched)

    def test_migration_persists_created_date(self) -> None:
        migrate_tags(self.paths)
        stored = read_pickle(self.paths.tag_file)
        self.assertIn("created_date", stored.columns)
        self.assertEqual(stored["created_date"].nunique(), 1)


if __name__ == "__main__":
    unittest.main()

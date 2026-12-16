from __future__ import annotations

import unittest

import pandas as pd

from wmyblog.guancha import merge_guancha_frames


class MergeGuanchaTests(unittest.TestCase):
    def test_fresh_rows_win_tags_survive_and_order_is_descending(self) -> None:
        fresh = pd.DataFrame(
            [
                {"first_reply_date": pd.Timestamp("2024-01-03"), "reply": "new3", "tag": ""},
                {"first_reply_date": pd.Timestamp("2024-01-01"), "reply": "new1", "tag": ""},
            ]
        )
        current = pd.DataFrame(
            [
                {"first_reply_date": pd.Timestamp("2024-01-02"), "reply": "old2", "tag": "t2"},
                {"first_reply_date": pd.Timestamp("2024-01-01"), "reply": "old1", "tag": "t1"},
                {"first_reply_date": pd.Timestamp("2024-01-04"), "reply": "old4", "tag": "t4"},
            ]
        )
        merged = merge_guancha_frames(fresh, current)
        self.assertEqual(
            list(merged["first_reply_date"].dt.day), [4, 3, 2, 1]
        )
        self.assertEqual(list(merged["reply"]), ["old4", "new3", "old2", "new1"])
        self.assertEqual(list(merged["tag"]), ["t4", "", "t2", "t1"])


if __name__ == "__main__":
    unittest.main()

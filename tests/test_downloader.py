from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from wmyblog.http import Downloader
from wmyblog.storage import read_pickle, write_pickle


class DownloaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.out_file = Path(self.temp.name) / "out.pkl"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_failed_urls_are_retried(self) -> None:
        attempts: dict[str, int] = {}

        def fake_fetch(urls: list[str], concurrency: int) -> list[dict]:
            rows = []
            for url in urls:
                attempts[url] = attempts.get(url, 0) + 1
                ok = attempts[url] >= 2
                rows.append(
                    {
                        "url": url,
                        "response": b"ok" if ok else Downloader.ERROR_RESPONSE,
                        "status": 200 if ok else 500,
                    }
                )
            return rows

        downloader = Downloader(["a", "b"], self.out_file, retries=3)
        downloader._run_async = fake_fetch  # type: ignore[method-assign]
        frame = downloader.run(concurrency=1)

        self.assertEqual(list(frame["status"]), [200, 200])
        self.assertEqual(attempts, {"a": 2, "b": 2})

    def test_successful_urls_are_skipped_without_override(self) -> None:
        write_pickle(
            pd.DataFrame(
                [
                    {"url": "a", "response": b"old", "status": 200},
                    {"url": "b", "response": b"", "status": 500},
                ]
            ),
            self.out_file,
        )
        fetched: list[str] = []

        def fake_fetch(urls: list[str], concurrency: int) -> list[dict]:
            fetched.extend(urls)
            return [{"url": url, "response": b"ok", "status": 200} for url in urls]

        downloader = Downloader(["a", "b"], self.out_file)
        downloader._run_async = fake_fetch  # type: ignore[method-assign]
        frame = downloader.run(concurrency=1)

        self.assertEqual(fetched, ["b"])
        self.assertTrue((frame["status"] == 200).all())

    def test_failed_refresh_does_not_replace_success(self) -> None:
        write_pickle(
            pd.DataFrame([{"url": "a", "response": b"old", "status": 200}]),
            self.out_file,
        )

        def fake_fetch(urls: list[str], concurrency: int) -> list[dict]:
            return [
                {"url": url, "response": Downloader.ERROR_RESPONSE, "status": 500}
                for url in urls
            ]

        downloader = Downloader(["a"], self.out_file, retries=2, override=True)
        downloader._run_async = fake_fetch  # type: ignore[method-assign]
        frame = downloader.run(concurrency=1)

        stored = read_pickle(self.out_file)
        self.assertEqual(frame.loc[0, "status"], 200)
        self.assertEqual(stored.loc[0, "response"], b"old")


if __name__ == "__main__":
    unittest.main()

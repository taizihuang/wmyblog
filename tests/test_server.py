from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

from wmyblog.config import Paths
from wmyblog.server import create_server
from wmyblog.storage import read_pickle, write_pickle


class LocalServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.paths = Paths(Path(self.temp.name))
        self.paths.data_dir.mkdir(parents=True)
        self.paths.html_dir.mkdir(parents=True)
        (self.paths.root / "index.html").write_text("local site", encoding="utf-8")
        (self.paths.html_dir / "index.html").write_text(
            "local article", encoding="utf-8"
        )
        write_pickle(
            pd.DataFrame([{"md5": "a", "tag": "old-a"}]),
            self.paths.tag_file,
        )

        self.server = create_server(self.paths, host="127.0.0.1", port=0)
        self.thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )
        self.thread.start()
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.temp.cleanup()

    def test_tag_endpoint_writes_local_table(self) -> None:
        body = json.dumps({"md5": "a", "tag": "new-a"}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base}/api/tag",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.load(response), {"md5": "a", "tag": "new-a"})

        stored = read_pickle(self.paths.tag_file)
        self.assertEqual(list(stored["tag"]), ["new-a"])
        self.assertIn("created_date", stored.columns)
        self.assertTrue(pd.notna(stored["created_date"]).all())

    def test_static_site_is_served_but_repo_data_is_not(self) -> None:
        with urllib.request.urlopen(f"{self.base}/html/index.html") as response:
            self.assertEqual(response.read(), b"local article")
        with self.assertRaises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"{self.base}/data/tag.pkl")
        self.assertEqual(missing.exception.code, 404)

    def test_cross_origin_tag_requests_are_rejected(self) -> None:
        body = json.dumps({"md5": "a", "tag": "new-a"}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base}/api/tag",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Origin": "https://example.com",
            },
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as rejected:
            urllib.request.urlopen(request)
        self.assertEqual(rejected.exception.code, 403)


if __name__ == "__main__":
    unittest.main()

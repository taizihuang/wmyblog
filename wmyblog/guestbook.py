"""Download the UDN guestbook pages."""

from __future__ import annotations

import logging

import pandas as pd
from bs4 import BeautifulSoup

from .config import GUESTBOOK_HEADERS, GUESTBOOK_PAGES, GUESTBOOK_URL, Paths
from .extractors import extract_guestbook_comments
from .http import Downloader
from .storage import read_pickle, write_pickle

LOGGER = logging.getLogger(__name__)

GUESTBOOK_COLUMNS = [
    "comment",
    "reply",
    "nickname",
    "comment_date",
    "first_reply_date",
    "latest_reply_date",
    "id",
    "md5",
    "deleted",
    "tag",
]


def download_guestbook(
    paths: Paths, *, proxy: str | None = None
) -> pd.DataFrame:
    urls = [GUESTBOOK_URL.format(page=page) for page in GUESTBOOK_PAGES]
    raw = Downloader(
        urls,
        paths.guest_raw_file,
        headers=GUESTBOOK_HEADERS,
        proxy=proxy,
        delay=1,
        override=True,
    ).run(concurrency=1)

    records: list[dict] = []
    for row in raw.itertuples(index=False):
        if row.status != 200:
            LOGGER.warning("skipping failed guestbook page %s", row.url)
            continue
        try:
            doc = BeautifulSoup(row.response, features="lxml")
        except Exception as exc:  # lxml can reject a truncated response
            LOGGER.warning("invalid guestbook response %s: %s", row.url, exc)
            continue
        records.extend(extract_guestbook_comments(doc))

    fresh = pd.DataFrame(records)
    if fresh.empty:
        fresh = pd.DataFrame(columns=GUESTBOOK_COLUMNS)
    else:
        fresh = fresh.sort_values("comment_date")
        fresh = fresh.loc[fresh["reply"] != ""]
        fresh = fresh.drop_duplicates("comment_date").reset_index(drop=True)

    # Guestbook entries have never been tagged, but keep the column for the
    # shared comment formatter and preserve any tags added manually later.
    current = read_pickle(paths.guest_file) if paths.guest_file.exists() else None
    tags: dict[str, str] = {}
    if current is not None and "tag" in current.columns:
        tags = dict(
            current.drop_duplicates("md5", keep="first")[["md5", "tag"]].values
        )
    fresh["tag"] = fresh["md5"].map(tags).fillna("")
    fresh = fresh[GUESTBOOK_COLUMNS]

    write_pickle(fresh, paths.guest_file)
    LOGGER.info("guestbook table updated (%s rows)", len(fresh))
    return fresh
